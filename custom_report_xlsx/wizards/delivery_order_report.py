import xlsxwriter
from io import BytesIO
from odoo import api, fields, models, _
from odoo.exceptions import UserError


class DeliveryOrderReport(models.TransientModel):
    _name = 'delivery.order.report'
    _description = 'Delivery Order Report'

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
        string='Plant',
        domain="[('usage', '=', 'internal')]",
    )
    transaction = fields.Boolean(string='Transaction')

    # ---------------------------------------------------------
    # Category domains
    # ---------------------------------------------------------

    def _get_approval_values(self, picking_id):
        picking = self.env['stock.picking'].browse(picking_id)

        return self.env['report.footer']._get_created_approved_by_values(
            picking
        )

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
            'url': '/delivery_order_report/download/excel?id=%s' % self.id,
            'target': 'new',
        }

    def action_preview(self):
        self.ensure_one()

        # Check for data before opening preview.
        self.get_data()

        return {
            'type': 'ir.actions.act_url',
            'url': '/delivery_order_report/preview?wizard_id=%s' % self.id,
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
            conditions.append("pl.schedule_date >= %s")
            params.append(
                fields.Datetime.to_datetime(self.date_from)
            )

        if self.date_to:
            conditions.append(
                "pl.schedule_date < %s"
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
                sp.name AS delivery,
                so.name AS sale_order_no,

                TO_CHAR(pl.schedule_date, 'DD/MM/YYYY') AS pl_date,
                CASE
                    WHEN sp.state = 'done'
                    THEN TO_CHAR(sp.scheduled_date, 'DD/MM/YYYY')
                    ELSE ''
                END AS actual_gl_date,

                am.invoice_no AS invoice_no,
                am.invoice_date AS invoice_date,

                rp.name AS customer,

                ROW_NUMBER() OVER (
                    PARTITION BY sp.id
                    ORDER BY sm.id
                ) AS do_item_line_count,

                sm.product_code AS product_code,
                pt.name->>'en_US' AS product_name,
                lot.lot_no AS lot_no,

                sm.base_qty AS base_qty,
                sm.base_uom_name AS base_uom,
                sm.sale_qty AS sale_qty,
                uu.name->>'en_US' AS sale_uom,
                CASE
                    WHEN sm.ground_qty ~ '[-+]?[0-9]*\.?[0-9]+'
                    THEN (
                        regexp_match(
                            sm.ground_qty,
                            '[-+]?[0-9]*\.?[0-9]+'
                        )
                    )[1]::NUMERIC
                    ELSE 0
                END AS inventory_qty,
                uom_inventory.name->>'en_US' AS inventory_uom,

                CASE
                    WHEN sp.state = 'done' THEN 'Complete'
                    ELSE 'Not Yet'
                END AS status,

                sp.loading_at AS loading_at,
                sp.unloading_at AS unloading_at,
                TO_CHAR(
                    sp.delivery_date,
                    'DD/MM/YYYY'
                ) AS delivery_date,
                sp.tc_info AS tc_info,
                sp.other_service AS other_service,
                sp.contact_info AS contact_info,
                sp.truck_info AS truck_info,

                TO_CHAR(
                    so.order_confirm_date,
                    'DD/MM/YYYY'
                ) AS order_confirm_date,

                REGEXP_REPLACE(
                    REGEXP_REPLACE(sp.note_html_to_text, '<[^>]+>', '', 'g'),
                    E'[\r\n]+',
                    ', ',
                    'g'
                ) AS remark

            FROM stock_picking sp

            LEFT JOIN stock_picking_type spt
                ON spt.id = sp.picking_type_id

            LEFT JOIN stock_move sm
                ON sm.picking_id = sp.id

            LEFT JOIN product_product pp
                ON pp.id = sm.product_id

            LEFT JOIN product_template pt
                ON pt.id = pp.product_tmpl_id

            LEFT JOIN product_category pc
                ON pc.id = pt.categ_id

            LEFT JOIN product_category pc_parent
                ON pc_parent.id = pc.parent_id

            LEFT JOIN LATERAL (
                SELECT STRING_AGG(DISTINCT lot.name, ', ' ORDER BY lot.name) AS lot_no
                FROM stock_move_line sml
                INNER JOIN stock_lot lot
                    ON lot.id = sml.lot_id
                WHERE sml.move_id = sm.id
            ) lot ON TRUE

            LEFT JOIN order_type ot
                ON ot.id = pc.order_type

            LEFT JOIN stock_location sl
                ON sl.id = sp.location_id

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

            LEFT JOIN stock_return sr
                ON sr.id = sp.stock_return_id

            WHERE sp.state NOT IN ('draft', 'cancel')
              AND spt.code = 'outgoing'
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
        sheet = workbook.add_worksheet('Delivery Order Report')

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
        remark_style = workbook.add_format({
            'font_name': 'Arial',
            'font_size': 9,
            'valign': 'vcenter',
            'align': 'left',
            'border': 1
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

        headers = [
            ('group', 'Group'),
            ('group_name', 'Group Name'),
            ('description', 'Description'),
            ('order_type', 'Order Type'),
            ('plant', 'Plant'),
            ('warehouse', 'Warehouse'),
            ('delivery', 'Delivery Order'),
            ('sale_order_no', 'Sale Order No'),
            ('pl_date', 'SN Date'),
            ('actual_gl_date', 'Actual GL Date'),
            ('invoice_no', 'Invoice No'),
            ('invoice_date', 'Invoice Date'),
            ('customer', 'Customer'),
            ('do_item_line_count', 'DO Item No'),
            ('product_code', 'Product Code'),
            ('product_name', 'Product Name'),
            ('lot_no', 'Lot No'),
            ('base_qty', 'Base Qty'),
            ('base_uom', 'Base UOM'),
            ('sale_qty', 'Sale Qty'),
            ('sale_uom', 'Sale UOM'),
            ('inventory_qty', 'Inventory Qty'),
            ('inventory_uom', 'Inventory UOM'),
            ('status', 'Status'),
            ('loading_at', 'Loading At'),
            ('unloading_at', 'Unloading To'),
            ('delivery_date', 'Delivery Date'),
            ('tc_info', 'TC Info'),
            ('other_service', 'Other Service'),
            ('contact_info', 'Contact Info'),
            ('truck_info', 'Truck Info'),
            ('order_confirm_date', 'Order Confirm Date'),
            ('remark', 'Remark'),
            ('approved_1_by', 'Created By'),
            ('approved_2_by', 'Approved By'),
        ]

        last_col = len(headers) - 1

        sheet.merge_range(
            0, 0, 0, last_col,
            'Delivery Order Report',
            title_style,
        )

        sheet.write(1, 0, 'From Date', header_style)
        sheet.write(
            1, 1,
            self.date_from.strftime('%d/%m/%Y') if self.date_from else '',
            cell_style,
        )
        sheet.write(1, 2, 'To Date', header_style)
        sheet.write(
            1, 3,
            self.date_to.strftime('%d/%m/%Y') if self.date_to else '',
            cell_style,
        )

        header_row = 3
        sheet.set_row(header_row, 33)

        for col, (field_name, label) in enumerate(headers):
            sheet.write(header_row, col, label, header_style)

        numeric_fields = {
            'do_item_line_count',
            'base_qty',
            'sale_qty',
            'inventory_qty',
        }

        for row, record in enumerate(records, start=header_row + 1):
            for col, (field_name, label) in enumerate(headers):
                value = record.get(field_name)

                if value is None or value is False:
                    value = ''

                if field_name in numeric_fields and value != '':
                    try:
                        sheet.write_number(
                            row, col, float(value), number_style
                        )
                    except (TypeError, ValueError):
                        sheet.write(row, col, str(value), cell_style)
                else:
                    if field_name == 'remark':
                        style = remark_style
                    elif field_name in {
                        'pl_date',
                        'actual_gl_date',
                        'invoice_date',
                        'delivery_date',
                        'order_confirm_date',
                        'status',
                    }:
                        style = center_style
                    else:
                        style = cell_style

                    sheet.write(
                        row, col,
                        str(value) if value != '' else '',
                        style,
                    )

        widths = [
            12, 20, 22, 16, 18, 18, 18, 18,
            14, 14, 24, 24, 28, 16, 18, 30,
            18, 15, 12, 15, 12, 17, 15, 14,
            18, 18, 18, 25, 25, 25, 25, 18, 40,
            30, 30,
        ]

        for col, width in enumerate(widths):
            sheet.set_column(col, col, width)

        sheet.freeze_panes(header_row + 1, 0)
        sheet.autofilter(
            header_row,
            0,
            header_row + len(records),
            last_col,
        )

        workbook.close()
        excel.seek(0)
        response.stream.write(excel.read())
        excel.close()
