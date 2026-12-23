import xlsxwriter
from io import BytesIO
from odoo import api, fields, models, _
from odoo.exceptions import UserError


class GroundStockAdjustmentReport(models.TransientModel):
    _name = 'ground.stock.adj.report'
    _description = 'Ground Stock Adjustment Report'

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

    def _get_approval_values(self, inventory_id):
        inventory = self.env['stock.inventory'].browse(inventory_id)

        return self.env['report.footer']._get_created_approved_by_values(
            inventory
        )
    # ---------------------------------------------------------
    # Actions
    # ---------------------------------------------------------
    def print_report(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_url',
            'url': '/ground_stock_adj_report/download/excel?id=%s' % self.id,
            'target': 'new',
        }

    def action_preview(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_url',
            'url': '/ground_stock_adj_report/preview?wizard_id=%s' % self.id,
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
            conditions.append("svl.create_date >= %s")
            params.append(
                fields.Datetime.to_datetime(self.date_from)
            )

        if self.date_to:
            conditions.append(
                "svl.create_date < %s"
            )
            params.append(
                fields.Datetime.to_datetime(self.date_to) +
                __import__('datetime').timedelta(days=1)
            )

        if self.location_ids:
            conditions.append('sinv.location_id IN %s')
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
                sinv.id AS inventory_id,
                pc.short_name AS "group",
                pc_parent.name AS group_name,
                pc.name AS description,
                ot.name AS order_type,
                TO_CHAR(svl.create_date,'DD/MM/YYYY') AS actual_date,
                sl_parent.name AS plant,
                sw.name AS waresl_parenthouse,
                sinv.sequence AS padj_no,
                COALESCE(ipc.material_doc_tem, 0) AS material_doc_tem,
                sm.product_code AS product_code,
                pt.name->>'en_US' AS product_name,
                svl.inventory_qty AS inventory_qty,
                uom_inventory.name->>'en_US' AS inventory_uom,
                svl.quantity AS base_qty,
                base_uom.name->>'en_US' AS base_uom
            FROM stock_inventory sinv
			LEFT JOIN stock_move sm
			    ON sm.inventory_id = sinv.id
			    AND sm.is_inventory = TRUE
			LEFT JOIN stock_valuation_layer svl
			    ON svl.stock_move_id = sm.id
            LEFT JOIN product_product pp
                ON pp.id = sm.product_id
            LEFT JOIN product_template pt
                ON pt.id = pp.product_tmpl_id
            LEFT JOIN product_category pc
                ON pc.id = pt.categ_id
            LEFT JOIN product_category pc_parent
                ON pc_parent.id = pc.parent_id
            LEFT JOIN order_type ot
                ON ot.id = pc.order_type

           LEFT JOIN stock_location sl
                ON sl.id = sinv.location_id
            LEFT JOIN stock_location sl_parent
                ON sl_parent.id = sl.location_id
            LEFT JOIN stock_warehouse sw
                ON sw.id = sl.warehouse_id
	    LEFT JOIN uom_uom uom_inventory
        ON uom_inventory.id = pt.inventory_uom_id
		LEFT JOIN uom_uom base_uom
		ON base_uom.id = pt.uom_id
		LEFT JOIN (
		    SELECT
		        stock_inventory_id,
		        product_product_id,
		        ROW_NUMBER() OVER (
		            PARTITION BY stock_inventory_id
		            ORDER BY product_product_id
		        ) AS material_doc_tem
		    FROM (
		        SELECT DISTINCT
		            stock_inventory_id,
		            product_product_id
		        FROM product_product_stock_inventory_rel
		    ) products
		) ipc
		    ON ipc.stock_inventory_id = sinv.id
		    AND ipc.product_product_id = sm.product_id
	    WHERE sinv.state NOT IN ('draft', 'cancel')
		      AND sinv.adjust_type = 'type_1'
		""" + where_extra + """
		    ORDER BY svl.create_date, sinv.id, sm.id
		"""

        self.env.cr.execute(query, params)
        records = self.env.cr.dictfetchall()

        # Cache approval values per Delivery Order
        approval_cache = {}

        for record in records:
            inventory_id = record.get('inventory_id')

            if inventory_id not in approval_cache:
                approval_cache[inventory_id] = self._get_approval_values(
                    inventory_id
                )

            approval_values = approval_cache[inventory_id]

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
        workbook = xlsxwriter.Workbook(excel, {'in_memory': True})
        sheet = workbook.add_worksheet('Ground Stock Adjustment Report')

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
        # Column headers (match SQL SELECT order)
        # ---------------------------------------------------------
        headers = [
            'Group',
            'Group Name',
            'Description',
            'Type',
            'Actual Date',
            'Plant',
            'Plant Desc',
            'PADJ No',
            'Material Doc.Item',
            'Material',
            'Material Description',
            'Inventory Qty',
            'Inventory UOM',
            'Base Qty',
            'Base UOM',
            'Created By',
            'Approved 1 By',
            'Approved 2 By',
        ]

        last_col = len(headers) - 1

        # Report title
        sheet.merge_range(
            0, 0, 0, last_col,
            'Ground Stock Adjustment Report',
            title_style,
        )
        sheet.set_row(0, 30)
        sheet.set_row(1, 15)
        sheet.write(2, 0, 'From Date', header_style)
        sheet.write(
            2, 1,
            self.date_from.strftime('%d/%m/%Y') if self.date_from else '',
            cell_style,
        )

        sheet.write(3, 0, 'To Date', header_style)
        sheet.write(
            3, 1,
            self.date_to.strftime('%d/%m/%Y') if self.date_to else '',
            cell_style,
        )

        sheet.set_row(4, 15)

        # ---------------------------------------------------------
        # Column Headers
        # ---------------------------------------------------------
        header_row = 5

        for col, header in enumerate(headers):
            sheet.write(header_row, col, header, header_style)

        sheet.set_row(header_row, 32)

        # Column widths
        column_widths = [
            12, 22, 25, 18, 14,
            18, 22, 18, 20, 20,
            35, 18, 18, 18, 18,
            25, 25, 25,
        ]

        for col, width in enumerate(column_widths):
            sheet.set_column(col, col, width)

        # ---------------------------------------------------------
        # Data rows
        # ---------------------------------------------------------
        row = header_row + 1

        if records:
            for record in records:
                # Text fields: columns 0-10
                text_fields = [
                    'group',
                    'group_name',
                    'description',
                    'order_type',
                    'actual_date',
                    'plant',
                    'waresl_parenthouse',
                    'padj_no',
                    'material_doc_tem',
                    'product_code',
                    'product_name',
                ]

                for col, field_name in enumerate(text_fields):
                    value = record.get(field_name)

                    if field_name == 'material_doc_tem' and value is not None:
                        try:
                            sheet.write_number(
                                row, col, int(value), center_style
                            )
                        except (TypeError, ValueError):
                            sheet.write(
                                row, col, str(value), center_style
                            )
                    else:
                        sheet.write(
                            row, col,
                            value if value is not None else '',
                            center_style if field_name == 'actual_date'
                            else cell_style,
                        )

                # Inventory Qty - column 11
                inventory_qty = record.get('inventory_qty')
                if inventory_qty not in (None, ''):
                    try:
                        sheet.write_number(
                            row, 11, float(inventory_qty), number_style
                        )
                    except (TypeError, ValueError):
                        sheet.write(row, 11, str(inventory_qty), cell_style)
                else:
                    sheet.write_blank(row, 11, None, number_style)

                # Inventory UOM - column 12
                sheet.write(
                    row, 12,
                    record.get('inventory_uom') or '',
                    center_style,
                )

                # Base Qty - column 13
                base_qty = record.get('base_qty')
                if base_qty not in (None, ''):
                    try:
                        sheet.write_number(
                            row, 13, float(base_qty), number_style
                        )
                    except (TypeError, ValueError):
                        sheet.write(row, 13, str(base_qty), cell_style)
                else:
                    sheet.write_blank(row, 13, None, number_style)

                # Base UOM - column 14
                sheet.write(
                    row, 14,
                    record.get('base_uom') or '',
                    center_style,
                )
                sheet.write(
                    row, 15,
                    record.get('created_by') or '',
                    cell_style,
                )

                sheet.write(
                    row, 16,
                    record.get('approved_1_by') or '',
                    cell_style,
                )

                sheet.write(
                    row, 17,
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
        # Return XLSX
        # ---------------------------------------------------------
        workbook.close()
        excel.seek(0)
        response.stream.write(excel.read())
        excel.close()
