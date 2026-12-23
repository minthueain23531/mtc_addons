import xlsxwriter
from odoo import api, models, fields, _
from odoo.exceptions import UserError
from io import BytesIO


class SaleOrderReport(models.TransientModel):
    _name = 'sale.order.report'
    _description = 'Sale Order Report'

    def _company_id_domain(self):
        return [('id', 'in', self.env.user.company_ids.ids)]

    company_id = fields.Many2one('res.company', 'Company', domain=_company_id_domain,
                                 default=lambda self: self.env.user.company_id.id)
    date_from = fields.Date(string="Date From")
    date_to = fields.Date(string="Date To")
    employee_ids = fields.Many2many('hr.employee', string='Sales Person')
    customer_ids = fields.Many2many(
        'res.partner',
        string='Customer',
        domain=[('customer_rank', '>', 0), ('active', '=', True)]
    )
    sale_team_ids = fields.Many2many('crm.team', string="Sale Team")
    customer_type_ids = fields.Many2many('res.partner.type', string="Customer Type")
    region_ids = fields.Many2many('res.country.state', string="Region")

    category_id = fields.Many2one(
        comodel_name="product.category",
        string="Category",
        domain="[('category_level', '=', 'level_1')]"
    )

    group_category_id = fields.Many2one(
        comodel_name="product.category",
        string="Group Category"
    )

    sub_category_id = fields.Many2one(
        comodel_name="product.category",
        string="Sub Category"
    )

    product_ids = fields.Many2many('product.product', string="Products")

    # Add these fields
    group_category_domain = fields.Char(compute='_compute_group_category_domain', store=False)
    sub_category_domain = fields.Char(compute='_compute_sub_category_domain', store=False)
    sale_order_no_ids = fields.Many2many('sale.order', string='Sales Order Number')
    sales_types_ids = fields.Many2many('sales.types', string='Sales Types')
    industry_ids = fields.Many2many('res.partner.industry', string='Industry')
    order_type_ids = fields.Many2many('order.type', string='Order Type')
    tax_type = fields.Selection([('non', 'Type B'), ('tax', 'Type A')], string="Voucher Type")
    branch_ids = fields.Many2many('res.branch', string='Branch')

    @api.onchange('category_id')
    def _onchange_category_id(self):
        self.group_category_id = False
        self.sub_category_id = False

    @api.onchange('group_category_id')
    def _onchange_group_category_id(self):
        self.sub_category_id = False

    @api.depends('category_id')
    def _compute_group_category_domain(self):
        for record in self:
            if record.category_id:
                record.group_category_domain = [
                    ('category_level', '=', 'level_2'),
                    ('parent_id', '=', record.category_id.id)
                ]
            else:
                record.group_category_domain = [('category_level', '=', 'level_2')]

    @api.depends('group_category_id')
    def _compute_sub_category_domain(self):
        for record in self:
            if record.group_category_id:
                record.sub_category_domain = [
                    ('category_level', '=', 'level_3'),
                    ('parent_id', '=', record.group_category_id.id)
                ]
            else:
                record.sub_category_domain = [('category_level', '=', 'level_3')]

    def print_report(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_url',
            'url': '/sale_order_report/download/excel?id=%s' % self.id,
            'target': 'new',
        }

    # Preview
    def action_preview(self):
        self.ensure_one()
        # Check whether report has data.
        self.get_data()
        return {
            'type': 'ir.actions.act_url',
            'url': '/sale_order_report/preview?wizard_id=%s' % self.id,
            'target': 'new',
        }

    def get_data(self):
        condition_str = " "

        if self.company_id:
            condition_str += " and sol.company_id = " + str(self.company_id.id)

        if self.date_from and self.date_to:
            condition_str += " and TO_CHAR(so.date_order, 'YYYY-MM-DD') between '" + str(self.date_from) + "' and '" + \
                             str(self.date_to) + "'"

        if self.customer_ids:
            cust_ids = tuple(self.customer_ids.ids)
            if len(cust_ids) == 1:
                condition_str += " and so.partner_id in ({})".format(cust_ids[0])
            else:
                condition_str += " and so.partner_id in {}".format(cust_ids)

        if self.employee_ids:
            emp_ids = tuple(self.employee_ids.ids)
            if len(emp_ids) == 1:
                condition_str += " and he.id in ({})".format(emp_ids[0])
            else:
                condition_str += " and he.id in {}".format(emp_ids)

        if self.sale_team_ids:
            team_ids = tuple(self.sale_team_ids.ids)
            if len(self.sale_team_ids) == 1:
                condition_str += " and so.team_id in ({})".format(team_ids[0])
            else:
                condition_str += " and so.team_id in {}".format(team_ids)

        if self.customer_type_ids:
            type_ids = tuple(self.customer_type_ids.ids)
            if len(self.customer_type_ids) == 1:
                condition_str += " and partner.partner_type_id in ({})".format(type_ids[0])
            else:
                condition_str += " and partner.partner_type_id in {}".format(type_ids)

        if self.region_ids:
            region_ids = tuple(self.region_ids.ids)
            if len(self.region_ids) == 1:
                condition_str += " and partner.state_id in ({})".format(region_ids[0])
            else:
                condition_str += " and partner.state_id in {}".format(region_ids)

        # Category filter - handle hierarchical categories
        if self.sub_category_id:
            condition_str += " and ptl.categ_id = " + str(self.sub_category_id.id)
        elif self.group_category_id:
            sub_categories = self.env['product.category'].search([
                ('parent_id', '=', self.group_category_id.id),
                ('category_level', '=', 'level_3')
            ])
            if sub_categories:
                categ_ids = tuple([self.group_category_id.id] + sub_categories.ids)
                if len(categ_ids) == 1:
                    condition_str += " and ptl.categ_id in ({})".format(categ_ids[0])
                else:
                    condition_str += " and ptl.categ_id in {}".format(categ_ids)
            else:
                condition_str += " and ptl.categ_id = " + str(self.group_category_id.id)
        elif self.category_id:
            group_categories = self.env['product.category'].search([
                ('parent_id', '=', self.category_id.id),
                ('category_level', '=', 'level_2')
            ])
            sub_categories = self.env['product.category'].search([
                ('parent_id', 'in', group_categories.ids),
                ('category_level', '=', 'level_3')
            ])
            all_category_ids = [self.category_id.id] + group_categories.ids + sub_categories.ids
            if all_category_ids:
                categ_ids = tuple(all_category_ids)
                if len(categ_ids) == 1:
                    condition_str += " and ptl.categ_id in ({})".format(categ_ids[0])
                else:
                    condition_str += " and ptl.categ_id in {}".format(categ_ids)

        if self.product_ids:
            prod_ids = tuple(self.product_ids.ids)
            if len(self.product_ids) == 1:
                condition_str += " and sol.product_id in ({})".format(prod_ids[0])
            else:
                condition_str += " and sol.product_id in {}".format(prod_ids)

        self.env.cr.execute("""
            SELECT
                TO_CHAR(so.create_date, 'DD/MM/YYYY') AS create_date,
                TO_CHAR(so.date_order, 'DD/MM/YYYY') AS sale_order_date,
                so.name AS sale_order_no,
				parent_so.name AS quotation_no,
				sw.name AS plant,
				rb.name as branch,
				ot.name AS order_type,
				st.name as sale_type,
				partner_type.type AS customer_type,
				employee.name AS sale_person,
				(
                    SELECT STRING_AGG(industry.name->>'en_US', ', ')
                    FROM res_partner_res_partner_industry_rel partner_industry_rel
                    INNER JOIN res_partner_industry industry 
                        ON industry.id = partner_industry_rel.res_partner_industry_id
                    WHERE partner_industry_rel.res_partner_id = partner.id
                ) AS industry,
				country_state.name AS region,
				partner.code AS customer_code,
				partner.name AS customer_name,
				pp.default_code AS material_code,
                ptl.name->>'en_US' AS material_description,
				sol.sale_qty AS sale_qty,
				uom_order.name->>'en_US' as sale_uom,
				sol.product_uom_qty as doc_qty,
				uom.name->>'en_US' as doc_uom,
				sol.base_qty as base_qty,
				sol.base_uom_name as base_uom,
				sol.price_unit AS price_unit,
				(sol.base_qty * sol.price_unit) AS net_value,
				COALESCE(
						NULLIF(sol.discount_amt, 0),
						sol.price_unit * sol.product_uom_qty * sol.discount / 100.0,
						0
					) AS discount_amount,
				sol.price_tax AS tax_amount,
				sol.price_total AS grand_total,
				company_currency.name AS document_currency,
                    so.exchange_rate,
				CASE
					WHEN so.state = 'cancel' THEN 'Cancel'
					WHEN so.is_closed THEN 'Close'
					ELSE 'Sale Order'
				END AS sale_order_status,
				sor.name->>'en_US' AS sales_order_status_reason,
				CASE
					WHEN sol.is_closed IS TRUE THEN 'Close'
					ELSE ''
				END AS line_status,
				sorl.name->>'en_US' AS sales_order_line_reason,
				CASE
					WHEN COALESCE(sol.base_qty, 0) =
						 (COALESCE(sol.base_qty, 0) - COALESCE(sol.qty_delivered, 0))
						THEN 'Draft'
					WHEN (COALESCE(sol.base_qty, 0) - COALESCE(sol.qty_delivered, 0)) = 0
						THEN 'Done'
					ELSE 'Partial'
				END AS delivery_status,
				create_partner.name AS created_by,
                employee.name AS sale_person,
				so.id AS sale_order_id,TO_CHAR(so.order_confirm_date, 'DD/MM/YYYY') AS order_confirm_date,
				sol.remark AS remark,
                sol.product_id                                              
            FROM sale_order so
				LEFT JOIN sale_order parent_so ON parent_so.id = so.parent_sale_order_id
                LEFT JOIN res_users rs ON rs.id = so.user_id
                LEFT JOIN hr_employee employee ON employee.id =so.employee_id
                LEFT JOIN res_users create_user ON create_user.id = so.create_uid
				LEFT JOIN res_partner create_partner ON create_partner.id = create_user.partner_id
                LEFT JOIN order_type ot ON ot.id = so.order_type
				LEFT JOIN sales_types st ON st.id=so.sales_types_id
				LEFT JOIN res_branch rb ON rb.id=so.branch_id   
                INNER JOIN sale_order_line sol ON so.id = sol.order_id
                LEFT JOIN stock_warehouse sw ON sw.id = sol.warehouse_id
                INNER JOIN res_partner partner ON partner.id = so.partner_id
                LEFT JOIN res_partner_type partner_type ON partner.partner_type_id = partner_type.id
                LEFT JOIN res_country_state country_state ON partner.state_id = country_state.id
                INNER JOIN product_product pp ON pp.id = sol.product_id
                INNER JOIN product_template ptl ON pp.product_tmpl_id = ptl.id
                INNER JOIN product_category pc ON ptl.categ_id = pc.id
                LEFT JOIN uom_uom uom ON uom.id = sol.product_uom
                    LEFT JOIN uom_uom uom_order
                        ON uom_order.id = COALESCE(ptl.sale_uom_id, sol.product_uom)
                LEFT JOIN res_currency company_currency ON company_currency.id = so.currency_id
                LEFT JOIN crm_team ct ON ct.id = so.team_id
				LEFT JOIN sale_order_reason sor ON sor.id = so.cancel_reason_id
				LEFT JOIN sale_order_reason sorl ON sorl.id = sol.close_reason_id
            WHERE so.state NOT IN ('draft', 'sent')
                  AND ptl.type IN ('consu', 'product', 'service')     
            """ + condition_str + """
            ORDER BY so.date_order, so.name
        """)

        records = self.env.cr.dictfetchall()

        if not records:
            raise UserError(_('There is no data available for the selected criteria.'))
        return records
    def _get_shipping_status_by_order(self, records):
        order_ids = list(dict.fromkeys(
            record.get('sale_order_id')
            for record in records
            if record.get('sale_order_id')
        ))
        sale_order_model = self.env['sale.order']
        shipping_status_field = sale_order_model.fields_get(
            ['shipping_status']
        )['shipping_status']
        status_labels = dict(shipping_status_field.get('selection', []))
        sale_orders = sale_order_model.browse(order_ids)
        return {
            sale_order.id: status_labels.get(
                sale_order.shipping_status,
                sale_order.shipping_status or '',
            )
            for sale_order in sale_orders
        }

    def _prepare_report_data(self):
        self.ensure_one()

        records = self.get_data()
        shipping_status_by_order = self._get_shipping_status_by_order(records)

        report_lines = []

        for record in records:
            report_lines.append({
                'create_date': record.get('create_date') or '',
                'sale_order_date': record.get('sale_order_date') or '',
                'sale_order_no': record.get('sale_order_no') or '',
                'quotation_no': record.get('quotation_no') or '',
                'plant': record.get('plant') or '',
                'branch': record.get('branch') or '',
                'order_type': record.get('order_type') or '',
                'sale_type': record.get('sale_type') or '',
                'customer_type': record.get('customer_type') or '',
                'sale_person': record.get('sale_person') or '',
                'industry': record.get('industry') or '',
                'region': record.get('region') or '',
                'customer_code': record.get('customer_code') or '',
                'customer_name': record.get('customer_name') or '',
                'material_code': record.get('material_code') or '',
                'material_description': record.get('material_description') or '',
                'sale_qty': record.get('sale_qty') or 0.0,
                'sale_uom': record.get('sale_uom') or '',
                'doc_qty': record.get('doc_qty') or 0.0,
                'doc_uom': record.get('doc_uom') or '',
                'base_qty': record.get('base_qty') or 0.0,
                'base_uom': record.get('base_uom') or '',
                'price_unit': record.get('price_unit') or 0.0,
                'net_value': record.get('net_value') or 0.0,
                'discount_amount': record.get('discount_amount') or 0.0,
                'tax_amount': record.get('tax_amount') or 0.0,
                'grand_total': record.get('grand_total') or 0.0,
                'document_currency': record.get('document_currency') or '',
                'exchange_rate': record.get('exchange_rate') or 0.0,
                'sale_order_status': record.get('sale_order_status') or '',
                'sales_order_status_reason': record.get('sales_order_status_reason') or '',
                'line_status': record.get('line_status') or '',
                'sales_order_line_reason': record.get('sales_order_line_reason') or '',
                'shipping_status': shipping_status_by_order.get(
                    record.get('sale_order_id'), ''
                ) or '',
                'delivery_status': record.get('delivery_status') or '',
                'created_by': record.get('created_by') or '',
                'order_confirm_date': record.get('order_confirm_date') or '',
                'remark': record.get('remark') or '',
            })

        return {
            'lines': report_lines,
            'count': len(report_lines),
        }

    def get_xlsx(self, response):
        report_data = self._prepare_report_data()
        records = report_data['lines']
        excel = BytesIO()
        workbook = xlsxwriter.Workbook(excel, {'in_memory': True})
        sheet = workbook.add_worksheet('Sale Order Report')

        # Styles
        title_style = workbook.add_format({
            'font_name': 'Arial',
            'font_size': 14,
            'valign': 'vcenter',
            'align': 'center',
            'bold': True,
            'bg_color': '#4472C4',
            'font_color': 'white',
        })

        header_style = workbook.add_format({
            'font_name': 'Arial',
            'font_size': 10,
            'bold': True,
            'valign': 'vcenter',
            'align': 'center',
            'border': 1,
            'bg_color': '#D9E1F2',
            'text_wrap': True,
        })

        cell_style = workbook.add_format({
            'font_name': 'Arial',
            'font_size': 9,
            'valign': 'vcenter',
            'align': 'left',
            'border': 1,
        })

        cell_center_style = workbook.add_format({
            'font_name': 'Arial',
            'font_size': 9,
            'valign': 'vcenter',
            'align': 'center',
            'border': 1,
        })

        number_style = workbook.add_format({
            'font_name': 'Arial',
            'font_size': 9,
            'valign': 'vcenter',
            'align': 'right',
            'border': 1,
            'num_format': '#,##0.00',
        })

        five_decimal = workbook.add_format({
            'font_name': 'Arial',
            'font_size': 9,
            'valign': 'vcenter',
            'align': 'right',
            'border': 1,
            'num_format': '#,##0.00000',
        })

        # Title
        y_offset = 0
        headers = [
            'Create Date',
            'Sale Order Date',
            'Sale Order No',
            'Sales Quotation',
            'Plant',
            'Branch',
            'Sale Order Type',
            'Sales Type',
            'Customer Type',
            'Sales Person',
            'Industry',
            'Region',
            'Customer Code',
            'Customer Name',
            'Material',
            'Material Description',
            'Sale Qty',
            'Sale UOM',
            'sale order qty (doc)',
            'sale order uom (doc)',
            'sale order qty (base)',
            'sale order uom (base)',
            'Unit Price',
            'Net Value',
            'Dis Amount',
            'Tax Amount',
            'Grand Total',
            'Document Currency',
            'Exchange Rate',
            'Sale Order Status',
            'Sale Order Status Reason',
            'Sales order Line Status',
            'Sales order Line Reason',
            'Shipping Status',
            'Delivery Status',
            'Created By',
            'Sale Person',
            'Order Confirm Date',
            'Remark'
        ]

        last_col = len(headers) - 1

        sheet.merge_range(
            y_offset, 0, y_offset, last_col,
            'Sale Order Report',
            title_style
        )

        y_offset += 2

        # Filter information
        filter_header = workbook.add_format({
            'font_name': 'Arial',
            'font_size': 9,
            'bold': True,
            'valign': 'vcenter',
            'bg_color': '#E7E6E6',
        })

        filter_value = workbook.add_format({
            'font_name': 'Arial',
            'font_size': 9,
            'valign': 'vcenter',
        })

        sheet.write(
            y_offset, 0, 'Date From:', filter_header
        )
        sheet.write(
            y_offset, 1,
            self.date_from.strftime('%d/%m/%Y') if self.date_from else '',
            filter_value
        )

        y_offset += 1

        sheet.write(
            y_offset, 0, 'Date To:', filter_header
        )
        sheet.write(
            y_offset, 1,
            self.date_to.strftime('%d/%m/%Y') if self.date_to else '',
            filter_value
        )

        y_offset += 2

        # Header row
        header_row = y_offset

        for col, header in enumerate(headers):
            sheet.write(header_row, col, header, header_style)

        # SQL field mapping and data types
        columns = [
            ('create_date', 'text'),
            ('sale_order_date', 'text'),
            ('sale_order_no', 'text'),
            ('quotation_no', 'text'),
            ('plant', 'text'),
            ('branch', 'text'),
            ('order_type', 'text'),
            ('sale_type', 'text'),
            ('customer_type', 'text'),
            ('sale_person', 'text'),
            ('industry', 'text'),
            ('region', 'text'),
            ('customer_code', 'text'),
            ('customer_name', 'text'),
            ('material_code', 'text'),
            ('material_description', 'text'),
            ('sale_qty', 'decimal'),
            ('sale_uom', 'text'),
            ('doc_qty', 'decimal'),
            ('doc_uom', 'text'),
            ('base_qty', 'decimal'),
            ('base_uom', 'text'),
            ('price_unit', 'number'),
            ('net_value', 'number'),
            ('discount_amount', 'number'),
            ('tax_amount', 'number'),
            ('grand_total', 'number'),
            ('document_currency', 'text'),
            ('exchange_rate', 'number'),
            ('sale_order_status', 'text'),
            ('sales_order_status_reason', 'text'),
            ('line_status', 'text'),
            ('sales_order_line_reason', 'text'),
            ('shipping_status', 'text'),
            ('delivery_status', 'text'),
            ('created_by', 'text'),
            ('sale_person', 'text'),
            ('order_confirm_date', 'text'),
            ('remark', 'text'),
        ]

        # Data rows
        for row, record in enumerate(records, start=header_row + 1):

            for col, (field_name, field_type) in enumerate(columns):
                value = record.get(field_name)

                if field_type == 'decimal':
                    sheet.write_number(
                        row, col,
                        float(value or 0.0),
                        five_decimal
                    )

                elif field_type == 'number':
                    sheet.write_number(
                        row, col,
                        float(value or 0.0),
                        number_style
                    )

                elif field_name in (
                        'create_date',
                        'sale_order_date',
                        'order_confirm_date',
                ):
                    sheet.write(
                        row, col,
                        value or '',
                        cell_center_style
                    )

                else:
                    sheet.write(
                        row, col,
                        value or '',
                        cell_style
                    )

        # Column widths
        sheet.set_column(0, 1, 15)
        sheet.set_column(2, 3, 20)
        sheet.set_column(4, 7, 16)
        sheet.set_column(8, 11, 18)
        sheet.set_column(12, 14, 20)
        sheet.set_column(15, 15, 35)
        sheet.set_column(16, 21, 15)
        sheet.set_column(22, 28, 18)
        sheet.set_column(29, 34, 22)
        sheet.set_column(35, 35, 16)
        sheet.set_column(36, 36, 25)
        sheet.set_column(37, 37, 16)
        sheet.set_column(38, 38, 30)

        # Freeze header row and enable filter
        sheet.freeze_panes(header_row + 1, 0)
        sheet.autofilter(
            header_row, 0,
            header_row + len(records),
            last_col
        )

        workbook.close()
        excel.seek(0)

        response.stream.write(excel.read())
        excel.close()