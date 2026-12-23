import xlsxwriter
from io import BytesIO
from odoo import api, fields, models, _
from odoo.exceptions import UserError

class MaterialUsageReport(models.TransientModel):
    _name = 'material.usage.report'
    _description = 'Material Usage Report'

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

    def _get_approval_values(self, usage_id):
        usage = self.env['material.usage'].browse(usage_id)

        return self.env['report.footer']._get_created_approved_by_values(
            usage
        )
    # ---------------------------------------------------------
    # Actions
    # ---------------------------------------------------------
    def print_report(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_url',
            'url': '/material_usage_report/download/excel?id=%s' % self.id,
            'target': 'new',
        }

    def action_preview(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_url',
            'url': '/material_usage_report/preview?wizard_id=%s' % self.id,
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
            conditions.append('mu.company_id = %s')
            params.append(self.company_id.id)

        if self.date_from:
            conditions.append("mu.scheduled_date >= %s")
            params.append(
                fields.Datetime.to_datetime(self.date_from)
            )

        if self.date_to:
            conditions.append("mu.scheduled_date < %s")
            params.append(
                fields.Datetime.to_datetime(self.date_to) +
                __import__('datetime').timedelta(days=1)
            )

        if self.location_ids:
            conditions.append('mu.location_id IN %s')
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
            conditions.append('mul.product_id IN %s')
            params.append(tuple(self.product_ids.ids))

        where_extra = ''
        if conditions:
            where_extra = ' AND ' + ' AND '.join(conditions)

        query = """
            SELECT
                mu.id AS usage_id,
                pc.short_name AS "group",
                pc_parent.name AS group_name,
                pc.name AS description,
                ot.name AS type,
                TO_CHAR(mu.scheduled_date,'DD/MM/YYYY') AS actual_date,
                sl_parent.name AS plant,
                sw.name AS plant_desc,
                mr.name AS MR,
                pr.name AS pr,
                mu.name AS mu_no,
                ROW_NUMBER() OVER (
                    PARTITION BY mu.id
                    ORDER BY mul.id
                ) AS material_doc_item,
                mul.product_code AS material,
                pt.name->>'en_US' AS material_description,
                mul.ground_qty AS inventory_qty,
                uom_inventory.name->>'en_US' AS inventory_uom,
                mul.base_qty AS base_qty,
                mul.base_uom_name AS base_uom,
                mul.remark AS remark
            FROM material_usage mu
                
            LEFT JOIN material_usage_line mul
                ON mul.material_id = mu.id
                
            LEFT JOIN product_product pp
                ON pp.id = mul.product_id
                
            LEFT JOIN product_template pt
                ON pt.id = pp.product_tmpl_id
                
            LEFT JOIN product_category pc
                ON pc.id = pt.categ_id
                
            LEFT JOIN product_category pc_parent
                ON pc_parent.id = pc.parent_id
                
            LEFT JOIN order_type ot
                ON ot.id = pc.order_type
            
            LEFT JOIN stock_location sl
                ON sl.id = mu.location_id
            
            LEFT JOIN stock_location sl_parent
                ON sl_parent.id = sl.location_id
            
            LEFT JOIN stock_warehouse sw
                ON sw.id = sl.warehouse_id
            
            LEFT JOIN  material_requisition mr
                ON mr.id = mu.mr_id
            
            LEFT JOIN material_requisition_purchase_request_rel mr_pr_rel
                ON mr_pr_rel.material_requisition_id = mr.id
            
            LEFT JOIN purchase_request pr
                ON pr.id = mr_pr_rel.purchase_request_id
            
            LEFT JOIN uom_uom uom_inventory
                ON uom_inventory.id = pt.uom_id

            WHERE mu.state = 'done'
        """ + where_extra + """
            ORDER BY mu.scheduled_date, mu.id, mul.id
        """

        self.env.cr.execute(query, params)
        records = self.env.cr.dictfetchall()

        # Cache approval values per Delivery Order
        approval_cache = {}

        for record in records:
            usage_id = record.get('usage_id')

            if usage_id not in approval_cache:
                approval_cache[usage_id] = self._get_approval_values(
                    usage_id
                )

            approval_values = approval_cache[usage_id]

            record.update({
                'created_by': approval_values.get('created_by', ''),
                'approved_1_by': approval_values.get('approved_1_by', ''),
                'approved_2_by': approval_values.get('approved_2_by', ''),
            })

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
        sheet = workbook.add_worksheet('Material Usage Report')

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

        date_style = workbook.add_format({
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
        # Column headers
        # ---------------------------------------------------------
        headers = [
            'Group',
            'Group Name',
            'Description',
            'Type',
            'Actual Date',
            'Plant',
            'Plant Description',
            'MR No',
            'PR No',
            'MU No',
            'Material Doc Item',
            'Material',
            'Material Description',
            'Inventory Qty',
            'Inventory UOM',
            'Base Qty',
            'Base UOM',
            'Remark',
            'Created By',
            'Approved By'
        ]

        # ---------------------------------------------------------
        # Column widths
        # ---------------------------------------------------------
        column_widths = [
            12,  # Group
            22,  # Group Name
            25,  # Description
            18,  # Type
            14,  # Actual Date
            20,  # Plant
            25,  # Plant Description
            18,  # MR No
            18,  # PR No
            18,  # MU No
            18,  # Material Doc Item
            18,  # Material
            35,  # Material Description
            18,  # Inventory Qty
            16,  # Inventory UOM
            18,  # Base Qty
            16,  # Base UOM
            35,  # Remark
            30,
            30
        ]

        for col, width in enumerate(column_widths):
            sheet.set_column(col, col, width)

        # ---------------------------------------------------------
        # Report title
        # ---------------------------------------------------------
        title = 'Material Usage Report'

        sheet.merge_range(
            0, 0, 0, len(headers) - 1,
            title,
            title_style,
        )
        sheet.set_row(0, 30)

        # From Date
        sheet.write(1, 0, 'From Date', header_style)
        sheet.write(
            1, 1,
            self.date_from.strftime('%d/%m/%Y') if self.date_from else '-',
            date_style,
        )

        # To Date
        sheet.write(2, 0, 'To Date', header_style)
        sheet.write(
            2, 1,
            self.date_to.strftime('%d/%m/%Y') if self.date_to else '-',
            date_style,
        )

        sheet.set_row(1, 22)
        sheet.set_row(2, 22)

        # Column headers
        header_row = 4


        for col, header in enumerate(headers):
            sheet.write(
                header_row,
                col,
                header,
                header_style,
            )

        sheet.set_row(header_row, 35)

        # ---------------------------------------------------------
        # Data rows
        # ---------------------------------------------------------
        start_row = header_row + 1

        for row_index, record in enumerate(records, start=start_row):

            # Text columns
            text_fields = [
                'group',
                'group_name',
                'description',
                'type',
                'actual_date',
                'plant',
                'plant_desc',
                'MR',
                'pr',
                'mu_no',
                'material',
                'material_description',
                'inventory_uom',
                'base_uom',
                'remark',
                'created_by',
                'approved_2_by',
            ]

            values = {
                'group': record.get('group'),
                'group_name': record.get('group_name'),
                'description': record.get('description'),
                'type': record.get('type'),
                'actual_date': record.get('actual_date'),
                'plant': record.get('plant'),
                'plant_desc': record.get('plant_desc'),
                'MR': record.get('MR'),
                'pr': record.get('pr'),
                'mu_no': record.get('mu_no'),
                'material': record.get('material'),
                'material_description': record.get('material_description'),
                'inventory_uom': record.get('inventory_uom'),
                'base_uom': record.get('base_uom'),
                'remark': record.get('remark'),
                'created_by': record.get('created_by'),
                'approved_2_by': record.get('approved_2_by'),

            }

            # Columns 0–9
            for col, field_name in enumerate(text_fields[:10]):
                value = values.get(field_name)

                sheet.write(
                    row_index,
                    col,
                    '' if value is None else str(value),
                    center_style if field_name == 'actual_date' else cell_style,
                )

            # Column 10: Material Doc Item
            item_count = record.get('material_doc_item') or 0

            sheet.write_number(
                row_index,
                10,
                int(item_count),
                center_style,
            )

            # Columns 11–12: Material and description
            for col, field_name in [(11, 'material'), (12, 'material_description')]:
                value = values.get(field_name)

                sheet.write(
                    row_index,
                    col,
                    '' if value is None else str(value),
                    cell_style,
                )

            # Column 13: Inventory Qty
            inventory_qty = record.get('inventory_qty')

            if inventory_qty not in (None, ''):
                try:
                    sheet.write_number(
                        row_index,
                        13,
                        float(inventory_qty),
                        number_style,
                    )
                except (TypeError, ValueError):
                    sheet.write(
                        row_index,
                        13,
                        str(inventory_qty),
                        cell_style,
                    )
            else:
                sheet.write_blank(row_index, 13, None, number_style)

            # Column 14: Inventory UOM
            value = values.get('inventory_uom')

            sheet.write(
                row_index,
                14,
                '' if value is None else str(value),
                cell_style,
            )

            # Column 15: Base Qty
            base_qty = record.get('base_qty')

            if base_qty not in (None, ''):
                try:
                    sheet.write_number(
                        row_index,
                        15,
                        float(base_qty),
                        number_style,
                    )
                except (TypeError, ValueError):
                    sheet.write(
                        row_index,
                        15,
                        str(base_qty),
                        cell_style,
                    )
            else:
                sheet.write_blank(row_index, 15, None, number_style)

            # Columns 16–17: Base UOM and Remark
            for col, field_name in [(16, 'base_uom'), (17, 'remark')]:
                value = values.get(field_name)

                sheet.write(
                    row_index,
                    col,
                    '' if value is None else str(value),
                    cell_style,
                )
            sheet.write(
                row_index,
                18,
                values.get('created_by') or '',
                cell_style,
            )

            # Column 19: Approved By
            sheet.write(
                row_index,
                19,
                values.get('approved_2_by') or '',
                cell_style,
            )

            sheet.set_row(row_index, 20)

        # ---------------------------------------------------------
        # No data
        # ---------------------------------------------------------
        if not records:
            sheet.merge_range(
                start_row,
                0,
                start_row,
                len(headers) - 1,
                'No data found',
                center_style,
            )

        # ---------------------------------------------------------
        # Excel settings
        # ---------------------------------------------------------
        last_row = start_row + max(len(records), 1) - 1
        last_col = len(headers) - 1

        sheet.freeze_panes(start_row, 0)

        if records:
            sheet.autofilter(
                header_row,
                0,
                start_row + len(records) - 1,
                last_col,
            )

        sheet.set_landscape()
        sheet.set_paper(9)  # A4
        sheet.fit_to_pages(1, 0)
        sheet.set_margins(0.25, 0.25, 0.50, 0.50)
        sheet.repeat_rows(header_row)
        sheet.set_default_row(20)

        # ---------------------------------------------------------
        # Close workbook and send response
        # ---------------------------------------------------------
        workbook.close()
        excel.seek(0)

        response.stream.write(excel.read())
        excel.close()

