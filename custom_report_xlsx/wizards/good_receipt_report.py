import xlsxwriter
from io import BytesIO
from odoo import api, fields, models, _
from odoo.exceptions import UserError

class GoodReceiptReport(models.TransientModel):
    _name = 'good.receipt.report'
    _description = 'Goods Receipt Report'

    def _company_id_domain(self):
        return [('id', 'in', self.env.user.company_ids.ids)]

    company_id = fields.Many2one(
        'res.company',
        string='Company',
        domain=_company_id_domain,
        default=lambda self: self.env.user.company_id.id,
    )
    date_from = fields.Date(string='From Date')
    date_to = fields.Date(string='To Date')

    category_id = fields.Many2one(
        'product.category',
        string='Main Category',
        domain="[('category_level', '=', 'level_1')]",
    )
    group_category_id = fields.Many2one(
        'product.category',
        string='Group Category',
    )
    sub_category_id = fields.Many2one(
        'product.category',
        string='Sub Category',
    )

    group_category_domain = fields.Char(
        compute='_compute_group_category_domain',
        store=False,
    )
    sub_category_domain = fields.Char(
        compute='_compute_sub_category_domain',
        store=False,
    )

    product_ids = fields.Many2many(
        'product.product',
        string='Products',
        domain="['|', ('company_id', '=', False), "
               "('company_id', '=', company_id)]",
    )
    location_ids = fields.Many2many(
        'stock.location',
        string='Locations',
        domain="[('usage', '=', 'internal')]",
    )
    transaction = fields.Boolean(string='Transaction')

    # ---------------------------------------------------------
    # Category domains
    # ---------------------------------------------------------
    @api.depends('category_id')
    def _compute_group_category_domain(self):
        for record in self:
            if record.category_id:
                record.group_category_domain = str([
                    ('category_level', '=', 'level_2'),
                    ('parent_id', '=', record.category_id.id),
                ])
            else:
                record.group_category_domain = str([
                    ('category_level', '=', 'level_2'),
                ])

    @api.depends('group_category_id')
    def _compute_sub_category_domain(self):
        for record in self:
            if record.group_category_id:
                record.sub_category_domain = str([
                    ('category_level', '=', 'level_3'),
                    ('parent_id', '=', record.group_category_id.id),
                ])
            else:
                record.sub_category_domain = str([
                    ('category_level', '=', 'level_3'),
                ])

    def _get_approval_values(self, picking_id):
        picking = self.env['stock.picking'].browse(picking_id)
        return self.env['report.footer']._get_created_approved_by_values(
            picking
        )
    # ---------------------------------------------------------
    # Actions
    # ---------------------------------------------------------
    def print_report(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_url',
            'url': '/good_receipt_report/download/excel?id=%s' % self.id,
            'target': 'new',
        }

    def action_preview(self):
        self.ensure_one()

        return {
            'type': 'ir.actions.act_url',
            'url': '/good_receipt_report/preview?wizard_id=%s' % self.id,
            'target': 'new',
        }

    # ---------------------------------------------------------
    # SQL data
    # ---------------------------------------------------------
    def get_data(self):
        self.ensure_one()
        conditions = []
        params = []

        if self.company_id:
            conditions.append('sm.company_id = %s')
            params.append(self.company_id.id)

        if self.date_from:
            conditions.append("sp.scheduled_date >= %s")
            params.append(
                fields.Datetime.to_datetime(self.date_from)
            )

        if self.date_to:
            conditions.append(
                "sp.scheduled_date < %s"
            )
            params.append(
                fields.Datetime.to_datetime(self.date_to) +
                __import__('datetime').timedelta(days=1)
            )

        if self.location_ids:
            conditions.append('sp.location_dest_id IN %s')
            params.append(tuple(self.location_ids.ids))

        # Category hierarchy
        if self.sub_category_id:
            category_ids = [self.sub_category_id.id]

        elif self.group_category_id:
            sub_categories = self.env['product.category'].search([
                ('parent_id', '=', self.group_category_id.id),
                ('category_level', '=', 'level_3'),
            ])
            category_ids = [
                self.group_category_id.id,
                *sub_categories.ids,
            ]

        elif self.category_id:
            group_categories = self.env['product.category'].search([
                ('parent_id', '=', self.category_id.id),
                ('category_level', '=', 'level_2'),
            ])
            sub_categories = self.env['product.category'].search([
                ('parent_id', 'in', group_categories.ids),
                ('category_level', '=', 'level_3'),
            ])
            category_ids = [
                self.category_id.id,
                *group_categories.ids,
                *sub_categories.ids,
            ]
        else:
            category_ids = []

        if category_ids:
            conditions.append('pt.categ_id IN %s')
            params.append(tuple(category_ids))

        if self.product_ids:
            conditions.append('sm.product_id IN %s')
            params.append(tuple(self.product_ids.ids))

        where_extra = ''
        if conditions:
            where_extra = ' AND ' + ' AND '.join(conditions)

        query = """
            SELECT
                sp.id AS picking_id,
                pc.short_name AS "group",
                pc_parent.name AS group_name,
                pc.name AS description,
                ot.name AS order_type,
                sl_parent.name AS plant,
                sw.name AS warehouse,
				TO_CHAR(sp.scheduled_date,'DD/MM/YYYY') AS actual_date,
              	 mr.mr_no AS mr_no,
				 pr.purchase_request_names AS pr_no,
				 po.name AS po_no,
				 sp.name AS grn_no,
		         rp.name AS vendor,
				ROW_NUMBER() OVER (
                    PARTITION BY sp.id
                    ORDER BY sm.id
                ) AS do_item_line_count,
	            sm.product_code AS product_code,
				pt.name->>'en_US' AS product_name,
				sm.ground_qty AS inventory_qty,
                uom_inventory.name->>'en_US' AS inventory_uom,
	  			sm.base_qty AS base_qty,
                sm.base_uom_name AS base_uom,
               	sm.remark AS remark
            FROM stock_picking sp

            LEFT JOIN stock_picking_type spt
                ON spt.id = sp.picking_type_id

            LEFT JOIN stock_move sm
                ON sm.picking_id = sp.id

			LEFT JOIN purchase_order_line pol
			    ON pol.id = sm.purchase_line_id
			
			LEFT JOIN purchase_order po
			    ON po.id = pol.order_id
	
			LEFT JOIN purchase_requisition pr
				ON pr.id = po.requisition_id
			LEFT JOIN (
			    SELECT
			        rel.purchase_request_id,
			        STRING_AGG(
			            DISTINCT mr.name,
			            '/' ORDER BY mr.name
			        ) AS mr_no
			    FROM material_requisition_purchase_request_rel rel
			    JOIN material_requisition mr
			        ON mr.id = rel.material_requisition_id
			    GROUP BY rel.purchase_request_id
			) mr
			    ON mr.purchase_request_id = pr.id
	
            LEFT JOIN product_product pp
                ON pp.id = sm.product_id

            LEFT JOIN product_template pt
                ON pt.id = pp.product_tmpl_id

            LEFT JOIN product_category pc
                ON pc.id = pt.categ_id

            LEFT JOIN product_category pc_parent
                ON pc_parent.id = pc.parent_id

            LEFT JOIN stock_lot lot
                ON lot.product_id = pp.id

            LEFT JOIN order_type ot
                ON ot.id = pc.order_type

            LEFT JOIN stock_location sl
                ON sl.id = sp.location_dest_id

            LEFT JOIN stock_location sl_parent
                ON sl_parent.id = sl.location_id

            LEFT JOIN stock_warehouse sw
                ON sw.id = sl.warehouse_id

            LEFT JOIN sale_order so
                ON so.id = sp.sale_id

            LEFT JOIN packing_lists pl
                ON pl.id = sp.packing_lists_id

            LEFT JOIN (
                SELECT
                    invoice_origin,
                    STRING_AGG(name, ', ' ORDER BY invoice_date)
                        AS invoice_no,
                    STRING_AGG(
                        TO_CHAR(invoice_date, 'DD/MM/YYYY'),
                        ', ' ORDER BY invoice_date
                    ) AS invoice_date
                FROM account_move
                WHERE move_type = 'out_invoice'
                  AND state != 'cancel'
                GROUP BY invoice_origin
            ) am
                ON am.invoice_origin = so.name

            LEFT JOIN uom_uom uu
                ON uu.id = pt.sale_uom_id

            LEFT JOIN res_partner rp
                ON rp.id = sm.partner_id

            LEFT JOIN uom_uom uom_inventory
                ON uom_inventory.id = pt.uom_id

            LEFT JOIN stock_sale_return sr
                ON sr.id = sp.stock_sale_return_id

            WHERE sp.state = 'done'
              AND spt.code = 'incoming'
              AND sr.id IS NULL
        """ + where_extra + """
            ORDER BY sp.date_done, sp.id, sm.id
        """

        self.env.cr.execute(query, params)
        records = self.env.cr.dictfetchall()

        # Cache approval values per Delivery Order
        approval_cache = {}

        for record in records:
            picking_id = record.get('picking_id')

            if picking_id not in approval_cache:
                approval_cache[picking_id] = self._get_approval_values(
                    picking_id
                )

            approval_values = approval_cache[picking_id]

            record.update({
                'created_by': approval_values.get('created_by', ''),
                'approved_1_by': approval_values.get('approved_1_by', ''),
                'approved_2_by': approval_values.get('approved_2_by', ''),
            })

        # Return an empty list so the preview can show "No data found".
        return records

    # ---------------------------------------------------------
    # Excel report
    # ---------------------------------------------------------
    def get_xlsx(self, response):
        self.ensure_one()
        records = self.get_data()

        excel = BytesIO()
        workbook = xlsxwriter.Workbook(
            excel,
            {'in_memory': True},
        )
        sheet = workbook.add_worksheet('Goods Receipt Report')

        # ---------------------------------------------------------
        # Styles
        # ---------------------------------------------------------
        title_style = workbook.add_format({
            'font_name': 'Arial',
            'font_size': 16,
            'bold': True,
            'align': 'center',
            'valign': 'vcenter',
            'bg_color': '#d3d3d3',
            'border': 1,
        })

        header_style = workbook.add_format({
            'font_name': 'Arial',
            'font_size': 10,
            'bold': True,
            'align': 'center',
            'valign': 'vcenter',
            'text_wrap': True,
            'bg_color': '#d3d3d3',
            'border': 1,
        })

        cell_style = workbook.add_format({
            'font_name': 'Arial',
            'font_size': 9,
            'valign': 'vcenter',
            'border': 1,
        })

        center_style = workbook.add_format({
            'font_name': 'Arial',
            'font_size': 9,
            'align': 'center',
            'valign': 'vcenter',
            'border': 1,
        })

        number_style = workbook.add_format({
            'font_name': 'Arial',
            'font_size': 9,
            'align': 'right',
            'valign': 'vcenter',
            'num_format': '#,##0.00000',
            'border': 1,
        })

        # ---------------------------------------------------------
        # Column definitions
        # Keep this order consistent with get_data() SQL.
        # ---------------------------------------------------------
        headers = [
            ('group', 'Group'),
            ('group_name', 'Group Name'),
            ('description', 'Description'),
            ('order_type', 'Type'),
            ('plant', 'Plant'),
            ('warehouse', 'Plant Desc'),
            ('actual_date', 'Actual Date'),
            ('mr_no', 'MR'),
            ('pr_no', 'PR'),
            ('po_no', 'PO'),
            ('grn_no', 'GRN No.'),
            ('vendor', 'Supplier Name'),
            ('do_item_line_count', 'Material Doc.Item'),
            ('product_code', 'Material'),
            ('product_name', 'Material description'),
            ('inventory_qty', 'Inventory Qty'),
            ('inventory_uom', 'Inventory UOM'),
            ('base_qty', 'Base Qty'),
            ('base_uom', 'Base UOM'),
            ('remark', 'Remark'),
            ('approved_1_by', 'Created By'),
            ('approved_2_by', 'Approved By'),
        ]

        last_col = len(headers) - 1

        # ---------------------------------------------------------
        # Report title
        # ---------------------------------------------------------
        sheet.merge_range(
            0, 0, 0, last_col,
            'Goods Receipt Report',
            title_style,
        )
        sheet.write(1, 0, 'From Date', header_style)
        sheet.write(
            1, 1,
            self.date_from.strftime('%d/%m/%Y') if self.date_from else '-',
            cell_style,
        )

        # To Date
        sheet.write(2, 0, 'To Date', header_style)
        sheet.write(
            2, 1,
            self.date_to.strftime('%d/%m/%Y') if self.date_to else '-',
            cell_style,
        )

        sheet.set_row(1, 22)
        sheet.set_row(2, 22)

        # Column headers
        header_row = 4

        for col, (field_name, label) in enumerate(headers):
            sheet.write(header_row, col, label, header_style)

        sheet.set_row(header_row, 32)

        # ---------------------------------------------------------
        # Column widths
        # ---------------------------------------------------------
        column_widths = {
            'group': 12,
            'group_name': 22,
            'description': 25,
            'order_type': 18,
            'plant': 18,
            'warehouse': 20,
            'actual_date': 14,
            'mr_no': 30,
            'pr_no': 25,
            'po_no': 22,
            'grn_no': 22,
            'vendor': 30,
            'do_item_line_count': 18,
            'product_code': 18,
            'product_name': 35,
            'inventory_qty': 18,
            'inventory_uom': 16,
            'base_qty': 18,
            'base_uom': 16,
            'remark': 40,
            'approved_1_by':35,
            'approved_2_by':35
        }

        for col, (field_name, label) in enumerate(headers):
            sheet.set_column(
                col,
                col,
                column_widths.get(field_name, 18),
            )

        # ---------------------------------------------------------
        # Data rows
        # ---------------------------------------------------------
        number_fields = {
            'inventory_qty',
            'base_qty',
        }

        center_fields = {
            'actual_date',
            'do_item_line_count',
        }

        for row_idx, record in enumerate(
                records,
                start=header_row + 1,
        ):
            for col_idx, (field_name, label) in enumerate(headers):
                value = record.get(field_name)

                if value is None or value is False:
                    value = ''

                if field_name in number_fields:
                    if value != '':
                        try:
                            sheet.write_number(
                                row_idx,
                                col_idx,
                                float(value),
                                number_style,
                            )
                        except (TypeError, ValueError):
                            sheet.write(
                                row_idx,
                                col_idx,
                                str(value),
                                cell_style,
                            )
                    else:
                        sheet.write_blank(
                            row_idx,
                            col_idx,
                            None,
                            number_style,
                        )

                elif field_name in center_fields:
                    sheet.write(
                        row_idx,
                        col_idx,
                        value,
                        center_style,
                    )

                else:
                    sheet.write(
                        row_idx,
                        col_idx,
                        str(value),
                        cell_style,
                    )

        # ---------------------------------------------------------
        # Empty report message
        # ---------------------------------------------------------
        if not records:
            sheet.merge_range(
                header_row + 1,
                0,
                header_row + 1,
                last_col,
                'No data found',
                center_style,
            )

        # ---------------------------------------------------------
        # Usability
        # ---------------------------------------------------------
        sheet.freeze_panes(header_row + 1, 0)

        if records:
            sheet.autofilter(
                header_row,
                0,
                header_row + len(records),
                last_col,
            )

        # ---------------------------------------------------------
        # Finish workbook and return response
        # ---------------------------------------------------------
        workbook.close()
        excel.seek(0)

        response.stream.write(excel.read())
        excel.close()