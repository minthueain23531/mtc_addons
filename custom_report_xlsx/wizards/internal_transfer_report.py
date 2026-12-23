import xlsxwriter
from io import BytesIO
from odoo import api, fields, models, _
from odoo.exceptions import UserError


class InternalTransferReport(models.TransientModel):
    _name = 'internal.transfer.report'
    _description = 'Internal Transfer Report'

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

    # ---------------------------------------------------------
    # Actions
    # ---------------------------------------------------------
    def print_report(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_url',
            'url': '/internal_transfer_report/download/excel?id=%s' % self.id,
            'target': 'new',
        }

    def _get_approval_values(self, picking_id):
        picking = self.env['stock.picking'].browse(picking_id)
        return self.env['report.footer']._get_created_approved_by_values(
            picking
        )

    def action_preview(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_url',
            'url': '/internal_transfer_report/preview?wizard_id=%s' % self.id,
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
                TO_CHAR(sp.scheduled_date,'DD/MM/YYYY') AS actual_date,
                 mr.name AS mr_no,
                 pr.name AS pr_no,
                 sp.name AS int_no,				
				 sl_source.complete_name AS source_location,
				 sl_dest.complete_name AS destination_location,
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

            LEFT JOIN material_requisition mr
			    ON mr.id = sp.mr_id
			
			LEFT JOIN material_requisition_purchase_request_rel mr_pr_rel
			    ON mr_pr_rel.material_requisition_id = mr.id
			
			LEFT JOIN purchase_request pr
			    ON pr.id = mr_pr_rel.purchase_request_id

            LEFT JOIN product_product pp
                ON pp.id = sm.product_id

            LEFT JOIN product_template pt
                ON pt.id = pp.product_tmpl_id

            LEFT JOIN product_category pc
                ON pc.id = pt.categ_id

            LEFT JOIN product_category pc_parent
                ON pc_parent.id = pc.parent_id

			LEFT JOIN stock_location sl_source
			    ON sl_source.id = sp.location_id
			
			LEFT JOIN stock_location sl_dest
			    ON sl_dest.id = sp.location_dest_id

            LEFT JOIN stock_lot lot
                ON lot.product_id = pp.id

            LEFT JOIN order_type ot
                ON ot.id = pc.order_type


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
              AND spt.code = 'internal'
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
        sheet = workbook.add_worksheet('Internal Transfer Report')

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
            'align': 'center',
        })

        remark_style = workbook.add_format({
            'font_name': 'Arial',
            'font_size': 9,
            'valign': 'vcenter',
            'border': 1,
            'align': 'left',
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
        # Report title
        # ---------------------------------------------------------
        headers = [
            'Group',
            'Group Name',
            'Description',
            'Type',
            'Actual Date',
            'From',
            'To',
            'MR',
            'PR',
            'INT No',
            'Material Doc.Item',
            'Material',
            'Material description',
            'Inventory Qty',
            'Inventory UOM',
            'Base Qty',
            'Base UOM',
            'Remark',
            'Created By',
            'Approved By'
        ]

        last_col = len(headers) - 1

        # Report title - Row 0
        sheet.merge_range(
            0, 0, 0, last_col,
            'Internal Transfer Report',
            title_style,
        )

        # From Date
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

        for col, header in enumerate(headers):
            sheet.write(header_row, col, header, header_style)

        sheet.set_row(header_row, 32)
        # ---------------------------------------------------------
        # Column headers
        # ---------------------------------------------------------
        header_row = 4

        for col, header in enumerate(headers):
            sheet.write(header_row, col, header, header_style)

        sheet.set_row(header_row, 32)

        # ---------------------------------------------------------
        # Column widths
        # ---------------------------------------------------------
        column_widths = {
            0: 12,  # Group
            1: 22,  # Group Name
            2: 25,  # Description
            3: 18,  # Order Type
            4: 14,  # Actual Date
            5: 18,  # MR No
            6: 22,  # PR No
            7: 18,  # INT No
            8: 30,  # Source Location
            9: 30,  # Destination Location
            10: 16,  # DO Item Line Count
            11: 18,  # Product Code
            12: 35,  # Product Name
            13: 18,  # Inventory Qty
            14: 18,  # Inventory UOM
            15: 18,  # Base Qty
            16: 18,  # Base UOM
            17: 40,  # Remark
            18: 35,
            19: 35
        }

        for col, width in column_widths.items():
            sheet.set_column(col, col, width)

        # ---------------------------------------------------------
        # Data rows
        # ---------------------------------------------------------
        row = header_row + 1

        if records:
            for record in records:
                # Text fields
                text_fields = [
                    'group',
                    'group_name',
                    'description',
                    'order_type',
                    'actual_date',
                    'source_location',
                    'destination_location',
                    'mr_no',
                    'pr_no',
                    'int_no',

                ]

                for col, field_name in enumerate(text_fields):
                    value = record.get(field_name)
                    sheet.write(
                        row,
                        col,
                        value if value is not None else '',
                        center_style if field_name == 'actual_date'
                        else cell_style,
                    )

                # DO item line count
                line_count = record.get('do_item_line_count')
                if line_count is not None:
                    sheet.write_number(
                        row, 10, int(line_count), center_style
                    )
                else:
                    sheet.write_blank(row, 10, None, center_style)

                # Product code
                sheet.write(
                    row, 11,
                    record.get('product_code') or '',
                    cell_style,
                )

                # Product name
                sheet.write(
                    row, 12,
                    record.get('product_name') or '',
                    cell_style,
                )

                # Inventory quantity
                inventory_qty = record.get('inventory_qty')
                if inventory_qty not in (None, ''):
                    try:
                        sheet.write_number(
                            row, 13,
                            float(inventory_qty),
                            number_style,
                        )
                    except (TypeError, ValueError):
                        sheet.write(
                            row, 13, str(inventory_qty), cell_style
                        )
                else:
                    sheet.write_blank(row, 13, None, number_style)

                # Inventory UOM
                sheet.write(
                    row, 14,
                    record.get('inventory_uom') or '',
                    center_style,
                )

                # Base quantity
                base_qty = record.get('base_qty')
                if base_qty not in (None, ''):
                    try:
                        sheet.write_number(
                            row, 15,
                            float(base_qty),
                            number_style,
                        )
                    except (TypeError, ValueError):
                        sheet.write(
                            row, 15, str(base_qty), cell_style
                        )
                else:
                    sheet.write_blank(row, 15, None, number_style)

                # Base UOM
                sheet.write(
                    row, 16,
                    record.get('base_uom') or '',
                    center_style,
                )

                # Remark
                sheet.write(
                    row, 17,
                    record.get('remark') or '',
                    remark_style,
                )
                sheet.write(
                    row, 18,
                    record.get('created_by') or '',
                    cell_style,
                )

                # Approved By
                sheet.write(
                    row, 19,
                    record.get('approved_2_by') or '',
                    cell_style,
                )

                row += 1

        else:
            sheet.merge_range(
                header_row + 1, 0,
                header_row + 1, last_col,
                'No data found',
                center_style,
            )

        # ---------------------------------------------------------
        # Freeze panes and filters
        # ---------------------------------------------------------
        sheet.freeze_panes(header_row + 1, 0)

        if records:
            sheet.autofilter(
                header_row, 0,
                header_row + len(records), last_col,
            )

        # ---------------------------------------------------------
        # Page setup
        # ---------------------------------------------------------
        sheet.set_landscape()
        sheet.fit_to_pages(1, 0)
        sheet.set_paper(9)  # A4
        sheet.repeat_rows(header_row)

        # ---------------------------------------------------------
        # Close workbook and return XLSX
        # ---------------------------------------------------------
        workbook.close()
        excel.seek(0)

        response.stream.write(excel.read())
        excel.close()
