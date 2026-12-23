import xlsxwriter
from odoo import api, models, fields, _
from odoo.exceptions import UserError
from io import BytesIO


class SaleOrderShippingStatusDependency(models.Model):
    _inherit = 'sale.order'

    @api.depends(
        'order_line',
        'order_line.product_id.product_tmpl_id.type',
        'order_line.base_qty',
        'order_line.is_closed',
        'order_line.packing_lists_line_ids',
        'order_line.packing_lists_line_ids.ori_base_qty',
        'order_line.packing_lists_line_ids.packing_lists_id.state',
    )
    def _compute_is_finish_shipping_note(self):
        return super()._compute_is_finish_shipping_note()

    @api.depends('is_finish_shipping_note', 'is_closed')
    def _compute_shipping_status(self):
        return super()._compute_shipping_status()


class SaleBalanceReport(models.TransientModel):
    _name = 'sale.balance.report'
    _description = 'Sale Order Balance Report'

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
    material_ids = fields.Many2many('product.product', string="Material")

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

    # Add these fields
    group_category_domain = fields.Char(compute='_compute_group_category_domain', store=False)
    sub_category_domain = fields.Char(compute='_compute_sub_category_domain', store=False)
    region_ids = fields.Many2many(
        'res.country.state',
        string="Region",
        domain="[('country_id.code', '=', 'MM')]",
        default=False,
    )
    sale_order_no_ids = fields.Many2many('sale.order', string='Sales Order Number')
    sales_types_ids = fields.Many2many('sales.types', string='Sales Types')
    industry_ids = fields.Many2many('res.partner.industry', string='Industry')
    order_type_ids = fields.Many2many('order.type', string='Order Type')
    tax_type = fields.Selection([('non', 'Type B'), ('tax', 'Type A')], string="Voucher Type")
    branch_ids = fields.Many2many('res.branch', string='Branch')

    def _default_myanmar_regions(self):
        myanmar = self.env['res.country'].search([('code', '=', 'MM')], limit=1)
        if myanmar:
            return self.env['res.country.state'].search([('country_id', '=', myanmar.id)]).ids
        return []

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
            'url': '/sale_order_balance_report/download/excel?id=%s' % self.id,
            'target': 'new',
        }

    # Preview
    def action_preview(self):
        self.ensure_one()

        # Check whether report has data.
        self.get_data()

        return {
            'type': 'ir.actions.act_url',
            'url': '/sale_order_balance_report/preview?wizard_id=%s' % self.id,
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
            employee_id = tuple(self.employee_ids.ids)
            if len(employee_id) == 1:
                condition_str += " and so.employee_id in ({})".format(employee_id[0])
            else:
                condition_str += " and so.employee_id in {}".format(employee_id)

        if self.sale_team_ids:
            team_ids = tuple(self.sale_team_ids.ids)
            if len(self.sale_team_ids) == 1:
                condition_str += " and so.team_id in ({})".format(team_ids[0])
            else:
                condition_str += " and so.team_id in {}".format(team_ids)

        if self.sale_order_no_ids:
            order_ids = tuple(self.sale_order_no_ids.ids)
            condition_str += " and so.id in {}".format(
                "({})".format(order_ids[0]) if len(order_ids) == 1 else order_ids
            )

        if self.sales_types_ids:
            sales_type_ids = tuple(self.sales_types_ids.ids)
            condition_str += " and so.sales_types_id in {}".format(
                "({})".format(sales_type_ids[0]) if len(sales_type_ids) == 1 else sales_type_ids
            )

        if self.order_type_ids:
            order_type_ids = tuple(self.order_type_ids.ids)
            condition_str += " and so.order_type in {}".format(
                "({})".format(order_type_ids[0]) if len(order_type_ids) == 1 else order_type_ids
            )

        if self.tax_type:
            condition_str += " and so.tax_type = '{}'".format(self.tax_type)

        if self.branch_ids:
            branch_ids = tuple(self.branch_ids.ids)
            condition_str += " and so.branch_id in {}".format(
                "({})".format(branch_ids[0]) if len(branch_ids) == 1 else branch_ids
            )

        if self.industry_ids:
            industry_ids = tuple(self.industry_ids.ids)
            condition_str += " and EXISTS (SELECT 1 FROM res_partner_res_partner_industry_rel industry_filter " \
                             "WHERE industry_filter.res_partner_id = partner.id " \
                             "AND industry_filter.res_partner_industry_id in {})".format(
                "({})".format(industry_ids[0]) if len(industry_ids) == 1 else industry_ids
            )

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
            # If sub category is selected (level_3), filter by it
            condition_str += " and ptl.categ_id = " + str(self.sub_category_id.id)
        elif self.group_category_id:
            # If group category is selected (level_2), get all its children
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
            # If main category is selected (level_1), get all its children and grandchildren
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

        self.env.cr.execute("""
                SELECT
                    TO_CHAR(so.create_date, 'DD/MM/YYYY') AS order_create_date,
                    TO_CHAR(so.date_order, 'DD/MM/YYYY') AS sale_order_date,
                    so.id AS sale_order_id,
                    so.name AS sale_order_no,
                    parent_so.name AS parent_sale_order_no,
                    he.name AS sales_person,
                    sw.name AS plant,
                    partner.name AS customer_name,
                    partner_type.type AS customer_type,
					rb.name as branch,
					st.name as sale_type,
                    ct.name->>'en_US' AS sale_team,
                    country_state.name AS region,
                    pp.default_code AS material,
                    ptl.name->>'en_US' AS item_description,
                    sol.product_id,
                    partner.code AS customer_code,
                    partner.name AS customer_name,
                    pc.category_code AS category_code,
                    sol.sale_qty AS sale_qty,
					uom_order.name->>'en_US' as sale_uom,
					sol.product_uom_qty as doc_qty,
					uom.name->>'en_US' as doc_uom,
					sol.base_qty as base_qty,
					sol.base_uom_name as base_uom,
					sm.base_qty AS delivered_qty,
					sm.base_uom_name AS delivered_uom,
                    sol.price_unit AS price,
                    (
                        SELECT STRING_AGG(industry.name->>'en_US', ', ')
                        FROM res_partner_res_partner_industry_rel partner_industry_rel
                        INNER JOIN res_partner_industry industry 
                            ON industry.id = partner_industry_rel.res_partner_industry_id
                        WHERE partner_industry_rel.res_partner_id = partner.id
                    ) AS industry,
                    (sol.base_qty * sol.price_unit) AS net_value,
					(sol.price_unit * sol.product_uom_qty) AS amount_before_discount,
					COALESCE(
						NULLIF(sol.discount_amt, 0),
						sol.price_unit * sol.product_uom_qty * sol.discount / 100.0,
						0
					) AS discount_amount,
                    sol.price_tax AS tax_amount,
                    sol.price_total AS grand_total,
                    company_currency.name AS document_currency,
                    so.exchange_rate,TO_CHAR(so.order_confirm_date, 'DD/MM/YYYY') AS confirm_date,
					CASE
                        WHEN so.state = 'cancel' THEN 'Cancel'
                        WHEN so.is_closed THEN 'Close'
                        ELSE 'Sale Order'
                    END AS sale_order_status,
					CASE
                        WHEN sol.is_closed IS TRUE THEN 'Close'
                        ELSE ''
                    END AS line_status,
                    CASE
                        WHEN COALESCE(sol.base_qty, 0) =
                             (COALESCE(sol.base_qty, 0) - COALESCE(sol.qty_delivered, 0))
                            THEN 'Draft'
                        WHEN (COALESCE(sol.base_qty, 0) - COALESCE(sol.qty_delivered, 0)) = 0
                            THEN 'Done'
                        ELSE 'Partial'
                    END AS delivery_status,
                    TO_CHAR(so.create_date, 'DD/MM/YYYY') AS created_date,
                    create_partner.name AS created_by,
                    he.name AS sales_employee,
                    sol.remark AS remark,
                    ot.name AS order_type,
                    (COALESCE(sol.base_qty, 0) - COALESCE(sol.qty_delivered, 0)) AS open_order_qty
                FROM sale_order so
                    LEFT JOIN sale_order parent_so ON parent_so.id = so.parent_sale_order_id
                    LEFT JOIN hr_employee he ON he.id = so.employee_id
                    LEFT JOIN res_users create_user ON create_user.id = so.create_uid
                    LEFT JOIN res_partner create_partner ON create_partner.id = create_user.partner_id
                    INNER JOIN sale_order_line sol ON so.id = sol.order_id
                    LEFT JOIN order_type ot ON ot.id = so.order_type
                    LEFT JOIN crm_team ct ON ct.id = so.team_id
                    LEFT JOIN stock_warehouse sw ON sw.id = sol.shipping_warehouse_id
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
                    LEFT JOIN LATERAL (
                        SELECT so.amount_untaxed * COALESCE(cr.rate, 1.0) as amount_untaxed_company
                        FROM res_currency company_curr
                        LEFT JOIN res_currency_rate cr
                            ON cr.currency_id = so.currency_id 
                            AND cr.name <= so.date_order
                            AND cr.company_id = so.company_id
                        WHERE company_curr.id = so.company_id
                        ORDER BY cr.name DESC
                        LIMIT 1
                    ) amount_untaxed_company_currency ON true
					LEFT JOIN res_branch rb ON rb.id=so.branch_id
					LEFT JOIN sales_types st ON st.id=so.sales_types_id
					LEFT JOIN (
						SELECT
							sale_line_id,
							SUM(base_qty) AS base_qty,
							MAX(base_uom_name) AS base_uom_name
						FROM stock_move
						WHERE state = 'done'
							AND sale_line_id IS NOT NULL
						GROUP BY sale_line_id
					) sm ON sm.sale_line_id = sol.id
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
        grand_total = 0.0

        for record in records:
            total = record.get('grand_total') or 0.0
            grand_total += total
            report_lines.append({
                'create_date': record.get('order_create_date') or '',
                'sale_order_date': record.get('sale_order_date') or '',
                'sale_order_no': record.get('sale_order_no') or '',
                'sales_quotation': record.get('parent_sale_order_no') or '',
                'plant': record.get('plant') or '',
                'branch': record.get('branch') or '',
                'sale_order_type': record.get('order_type') or '',
                'sales_type': record.get('sale_type') or '',
                'sale_team': record.get('sale_team') or '',
                'customer_type': record.get('customer_type') or '',
                'industry': record.get('industry') or '',
                'region': record.get('region') or '',
                'customer_code': record.get('customer_code') or '',
                'customer_name': record.get('customer_name') or '',
                'material': record.get('material') or '',
                'item_description': record.get('item_description') or '',
                'sale_qty': record.get('sale_qty') or 0.0,
                'sale_uom': record.get('sale_uom') or '',
                'doc_qty': record.get('doc_qty') or 0.0,
                'doc_uom': record.get('doc_uom') or '',
                'base_qty': record.get('base_qty') or 0.0,
                'base_uom': record.get('base_uom') or '',
                'delivered_qty': record.get('delivered_qty') or 0.0,
                'delivered_uom': record.get('delivered_uom') or '',
                'open_order_qty': record.get('open_order_qty') or 0.0,
                'unit_price': record.get('price') or 0.0,
                'net_value': record.get('net_value') or 0.0,
                'discount_amount': record.get('discount_amount') or 0.0,
                'tax_amount': record.get('tax_amount') or 0.0,
                'grand_total': total,
                'document_currency': record.get('document_currency') or '',
                'exchange_rate': record.get('exchange_rate') or 0.0,
                'sale_order_status': record.get('sale_order_status') or '',
                'line_status': record.get('line_status') or '',
                'shipping_status': shipping_status_by_order.get(
                    record.get('sale_order_id'), ''
                ) or '',
                'delivery_status': record.get('delivery_status') or '',
                'created_by': record.get('created_by') or '',
                'sales_employee': record.get('sales_employee') or '',
                'order_confirm_date': record.get('confirm_date') or '',
                'remark': record.get('remark') or '',
            })

        return {
            'lines': report_lines,
            'grand_total': grand_total,
            'count': len(report_lines),
        }
    def get_xlsx(self, response):
        records = self.get_data()
        shipping_status_by_order = self._get_shipping_status_by_order(records)
        excel = BytesIO()
        workbook = xlsxwriter.Workbook(excel, {'in_memory': True})
        sheet = workbook.add_worksheet('Sale Order Balance Report')

        # Define styles
        title_style = workbook.add_format({
            'font_name': 'Arial', 'font_size': 14,
            'valign': 'vcenter', 'align': 'center', 'bold': True,
            'bg_color': '#4472C4', 'font_color': 'white',
        })

        header_style = workbook.add_format({
            'font_name': 'Arial', 'font_size': 10, 'bold': True,
            'valign': 'vcenter', 'align': 'center', 'border': 1,
            'bg_color': '#D9E1F2', 'text_wrap': True,
        })

        cell_style = workbook.add_format({
            'font_name': 'Arial', 'font_size': 9,
            'valign': 'vcenter', 'border': 1,
        })

        cell_center_style = workbook.add_format({
            'font_name': 'Arial', 'font_size': 9,
            'valign': 'vcenter', 'align': 'center', 'border': 1,
        })
        five_decimal_style = workbook.add_format({
            'font_name': 'Arial', 'font_size': 9,
            'valign': 'vcenter', 'align': 'right', 'border': 1,
            'num_format': '#,##0.00000'
        })

        number_style = workbook.add_format({
            'font_name': 'Arial', 'font_size': 9,
            'valign': 'vcenter', 'align': 'right', 'border': 1,
            'num_format': '#,##0.00000'
        })
        integer_style = workbook.add_format({
            'font_name': 'Arial', 'font_size': 9,
            'valign': 'vcenter', 'align': 'right', 'border': 1,
            'num_format': '#,##0'
        })
        price_style = workbook.add_format({
            'font_name': 'Arial', 'font_size': 9,
            'valign': 'vcenter', 'align': 'right', 'border': 1,
            'num_format': '#,##0.00'
        })
        unit_style = workbook.add_format({
            'font_name': 'Arial', 'font_size': 9,
            'valign': 'vcenter', 'align': 'right', 'border': 1,
            'num_format': '#,##0.0000'
        })

        # Write title
        y_offset = 0
        sheet.merge_range(y_offset, 0, y_offset, 38, 'Sale Order Balance Report', title_style)
        y_offset += 2

        # Write filter information
        filter_header = workbook.add_format({
            'font_name': 'Arial', 'font_size': 9, 'bold': True,
            'valign': 'vcenter', 'bg_color': '#E7E6E6',
        })
        filter_value = workbook.add_format({
            'font_name': 'Arial', 'font_size': 9,
            'valign': 'vcenter',
        })

        sheet.write(y_offset, 0, 'Date From:', filter_header)
        sheet.write(y_offset, 1, self.date_from.strftime('%d/%m/%Y') if self.date_from else '', filter_value)
        y_offset += 1
        sheet.write(y_offset, 0, 'Date To:', filter_header)
        sheet.write(y_offset, 1, self.date_to.strftime('%d/%m/%Y') if self.date_to else '', filter_value)
        y_offset += 2

        # Define headers
        headers = [
            'Create Date',
            'Sale Order Date',
            'Sale Order No',
            'Sales Quotation',
            'Plant',
            'Branch',
            'Sale Order Type',
            'Sales Type',
            'Sale Team',
            'Customer Type',
            'Industry',
            'Region',
            'Customer Code',
            'Customer Name',
            'Material',
            'Material Description',
            'Sale Qty',
            'Sale Uom',
            'Sale Order Qty (doc)',
            'Sale Order Uom (doc)',
            'Sale Order Qty (base)',
            'Sale Order Uom (base)',
            'Delivered Qty (base)',
            'Delivered uom (base)',
            'Open Order Qty(base)',
            'Unit Price',
            'Net Value',
            'Dis Amount',
            'Tax Amount',
            'Grand Total',
            'Document Currency',
            'Exchange Rate',
            'Sales order Status',
            'Sales order Line Status',
            'Shipping Status',
            'Delivery Status',
            'Created By',
            'Sale Person',
            'Order Confirm Date',
            'Remark'
        ]

        # Write headers
        for col, header in enumerate(headers):
            sheet.write(y_offset, col, header, header_style)

        # Write data rows
        for record in records:
            y_offset += 1
            col = 0

            # Get product to access category hierarchy
            product = self.env['product.product'].browse(record.get('product_id'))

            sheet.write(y_offset, col, record.get('order_create_date', ''), cell_center_style)
            col += 1
            sheet.write(y_offset, col, record.get('sale_order_date', ''), cell_center_style)
            col += 1
            sheet.write(y_offset, col, record.get('sale_order_no', ''), cell_style)
            col += 1
            sheet.write(y_offset, col, record.get('parent_sale_order_no', ''), cell_style)
            col += 1
            sheet.write(y_offset, col, record.get('plant', ''), cell_style)
            col += 1
            sheet.write(y_offset, col, record.get('branch', ''), cell_style)
            col += 1
            sheet.write(y_offset, col, record.get('order_type', ''), cell_style)
            col += 1
            sheet.write(y_offset, col, record.get('sale_type', ''), cell_style)
            col += 1
            sheet.write(y_offset, col, record.get('sale_team', ''), cell_style)
            col += 1
            sheet.write(y_offset, col, record.get('customer_type', ''), cell_style)
            col += 1
            sheet.write(y_offset, col, record.get('industry', ''), cell_style)
            col += 1
            sheet.write(y_offset, col, record.get('region', ''), cell_style)
            col += 1
            sheet.write(y_offset, col, record.get('customer_code', ''), cell_style)
            col += 1
            sheet.write(y_offset, col, record.get('customer_name', ''), cell_style)
            col += 1
            sheet.write(y_offset, col, record.get('material', ''), cell_style)
            col += 1
            sheet.write(y_offset, col, record.get('item_description', ''), cell_style)
            col += 1
            sheet.write(y_offset, col, record.get('sale_qty', '0.0'), five_decimal_style)
            col += 1
            sheet.write(y_offset, col, record.get('sale_uom', ''), cell_style)
            col += 1
            sheet.write(y_offset, col, record.get('doc_qty', 0.0), five_decimal_style)
            col += 1
            sheet.write(y_offset, col, record.get('doc_uom', 0.0), cell_style)
            col += 1
            sheet.write(y_offset, col, record.get('base_qty', 0.0), five_decimal_style)
            col += 1
            sheet.write(y_offset, col, record.get('base_uom', 0.0), cell_style)
            col += 1
            sheet.write(y_offset, col, record.get('delivered_qty', 0.0), five_decimal_style)
            col += 1
            sheet.write(y_offset, col, record.get('delivered_uom', 0.0), cell_style)
            col += 1

            sheet.write(y_offset, col, record.get('open_order_qty', 0.0), five_decimal_style)
            col += 1
            sheet.write(y_offset, col, record.get('price', 0.0), price_style)
            col += 1
            sheet.write(y_offset, col, record.get('net_value', 0.0), price_style)
            col += 1
            sheet.write(y_offset, col, record.get('discount_amount', 0.0), price_style)
            col += 1
            sheet.write(y_offset, col, record.get('tax_amount', 0.0), price_style)
            col += 1
            sheet.write(y_offset, col, record.get('grand_total', 0.0), price_style)
            col += 1
            sheet.write(y_offset, col, record.get('document_currency', 0.0), cell_style)
            col += 1
            sheet.write(y_offset, col, record.get('exchange_rate', 0.0), cell_style)
            col += 1
            sheet.write(y_offset, col, record.get('sale_order_status', 0.0), cell_style)
            col += 1
            sheet.write(y_offset, col, record.get('line_status', 0.0), cell_style)
            col += 1
            sheet.write(y_offset,col,shipping_status_by_order.get(record.get('sale_order_id'), ''),cell_style,)
            col += 1
            sheet.write(y_offset, col, record.get('delivery_status', ''), cell_style)
            col += 1
            sheet.write(y_offset, col, record.get('created_by', ''), cell_style)
            col += 1
            sheet.write(y_offset, col, record.get('sales_employee', ''), cell_style)
            col += 1
            sheet.write(y_offset, col, record.get('confirm_date', ''), cell_style)
            col += 1
            sheet.write(y_offset, col, record.get('remark'), cell_style)

        # Set widths by column index to keep every column independent.
        column_widths = [
            15, 18, 20, 25, 20, 15, 20, 18, 22, 18,
            24, 18, 16, 30, 16, 36, 14, 14, 18, 18,
            18, 18, 18, 18, 18, 16, 18, 16, 16, 18,
            20, 16, 20, 22, 22, 18, 20, 22, 18, 35,
        ]
        for col, width in enumerate(column_widths):
            sheet.set_column(col, col, width)

        # Freeze header row
        sheet.freeze_panes(y_offset - len(records), 0)

        workbook.close()
        excel.seek(0)
        response.stream.write(excel.read())
        excel.close()
