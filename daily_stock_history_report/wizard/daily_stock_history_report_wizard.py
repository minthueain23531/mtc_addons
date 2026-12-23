from io import BytesIO
import xlsxwriter
from odoo import models, fields, api, _
from datetime import date, timedelta


class DailyStockHistoryWizard(models.TransientModel):
    _name = 'daily.stock.history.report.wizard'
    _description = 'Daily Stock History Report Wizard'

    from_date = fields.Date(string='From Date', required=True, default=lambda self: date.today().replace(day=1))
    to_date = fields.Date(string='To Date', required=True, default=fields.Date.context_today)
    location_ids = fields.Many2many('stock.location', string='Locations', domain=[('usage', '=', 'internal')])
    filter_product_ids = fields.Many2many('product.product', string='Products')
    category_id = fields.Many2one('product.category', string="Main Category", domain=[('parent_id', '=', False)])
    group_category_id = fields.Many2one('product.category', string="Group Category")
    sub_category_id = fields.Many2one('product.category', string="Sub Category")
    group_category_domain = fields.Char(compute='_compute_group_category_domain', readonly=True)
    sub_category_domain = fields.Char(compute='_compute_sub_category_domain', readonly=True)
    is_transactions = fields.Boolean(string="Is Transactions?", default=True)

    @api.depends('category_id')
    def _compute_group_category_domain(self):
        for record in self:
            record.group_category_domain = str(
                [('parent_id', '=', record.category_id.id)]) if record.category_id else str([])

    @api.depends('group_category_id')
    def _compute_sub_category_domain(self):
        for record in self:
            record.sub_category_domain = str(
                [('parent_id', '=', record.group_category_id.id)]) if record.group_category_id else str([])

    def print_excel(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_url',
            'url': '/daily_stock_history_report_wizard/download/excel?id=%s' % self.id,
            'target': 'new',
        }

    def action_preview(self):
        self.ensure_one()
        self.get_data()
        return {
            'type': 'ir.actions.act_url',
            'url': '/daily_stock_history_report_wizard/preview?wizard_id=%s' % self.id,
            'target': 'new',
        }

    def get_data(self):
        params = {
            'from_date': self.from_date,
            'to_date': self.to_date,
            'is_transactions': self.is_transactions,
            'tz': self.env.user.tz or 'UTC',
        }
        conditions = ""

        if self.filter_product_ids:
            conditions += " AND pp.id IN %(product_ids)s"
            params['product_ids'] = tuple(self.filter_product_ids.ids)

        target_categ = self.sub_category_id or self.group_category_id or self.category_id
        if target_categ:
            all_categ_ids = self.env['product.category'].search([('id', 'child_of', target_categ.id)]).ids
            conditions += " AND pt.categ_id IN %(categ_ids)s"
            params['categ_ids'] = tuple(all_categ_ids)

        if self.location_ids:
            loc_ids = self.location_ids.ids
        else:
            loc_ids = self.env['stock.location'].search([('usage', '=', 'internal')]).ids
        if not loc_ids:
            return []
        params['locs'] = tuple(loc_ids)

        self.env['stock.quant'].flush_model(['product_id', 'location_id', 'quantity'])
        # Carry any stock missing from the move history into the historical opening.
        query = f"""
            WITH report_products AS (
                SELECT pp.id, pt.uom_id, pt.inventory_uom_id
                FROM product_product pp
                JOIN product_template pt ON pt.id = pp.product_tmpl_id
                WHERE TRUE {conditions}
            ),
            movement_lines AS (
                SELECT sml.date,
                       sml.product_id,
                       sml.location_dest_id AS location_id,
                       TRUE AS is_in,
                       sml.quantity,
                       sml.product_uom_id,
                       sml.inventory_qty,
                       sml.move_id
                FROM stock_move_line sml
                WHERE sml.state = 'done'
                  AND sml.location_dest_id IN %(locs)s

                UNION ALL

                SELECT sml.date,
                       sml.product_id,
                       sml.location_id AS location_id,
                       FALSE AS is_in,
                       sml.quantity,
                       sml.product_uom_id,
                       sml.inventory_qty,
                       sml.move_id
                FROM stock_move_line sml
                WHERE sml.state = 'done'
                  AND sml.location_id IN %(locs)s
            ),
            movement AS (
                SELECT (ml.date AT TIME ZONE 'UTC' AT TIME ZONE %(tz)s)::date AS move_date,
                       ml.product_id,
                       ml.location_id,
                       ml.is_in,
                       ROUND(ml.quantity::numeric * base_uom.factor::numeric
                             / (doc_uom.factor::numeric * base_uom.rounding::numeric))
                           * base_uom.rounding::numeric AS base_qty,
                       COALESCE(ml.inventory_qty, 0)::numeric AS inventory_qty,
                       ml.move_id
                FROM movement_lines ml
                JOIN report_products p ON p.id = ml.product_id
                JOIN uom_uom doc_uom ON doc_uom.id = ml.product_uom_id
                JOIN uom_uom base_uom ON base_uom.id = p.uom_id
            ),
            movement_totals AS (
                SELECT m.location_id, m.product_id,
                       SUM(CASE WHEN m.is_in THEN m.base_qty ELSE -m.base_qty END) AS net_base,
                       SUM(CASE WHEN m.is_in THEN m.base_qty ELSE -m.base_qty END)
                           FILTER (WHERE m.move_date < %(from_date)s) AS opening_base,
                       SUM(CASE WHEN m.is_in THEN m.inventory_qty ELSE -m.inventory_qty END)
                           FILTER (WHERE m.move_date < %(from_date)s) AS opening_inventory
                FROM movement m
                GROUP BY m.location_id, m.product_id
            ),
            on_hand AS (
                SELECT q.location_id, q.product_id, SUM(q.quantity::numeric) AS base_qty
                FROM stock_quant q
                JOIN report_products p ON p.id = q.product_id
                WHERE q.location_id IN %(locs)s
                GROUP BY q.location_id, q.product_id
            ),
            opening_baseline AS (
                SELECT location_id, product_id,
                       COALESCE(m.opening_base, 0) AS opening_base,
                       COALESCE(m.opening_inventory, 0) AS opening_inventory,
                       COALESCE(q.base_qty - COALESCE(m.net_base, 0), 0) AS stock_difference
                FROM movement_totals m
                FULL JOIN on_hand q USING (location_id, product_id)
            ),
            opening AS (
                SELECT b.location_id, b.product_id,
                       b.opening_base + b.stock_difference AS opening_base,
                       b.opening_inventory + COALESCE(
                           ROUND(b.stock_difference * inventory_uom.factor::numeric
                                 / (base_uom.factor::numeric * inventory_uom.rounding::numeric))
                               * inventory_uom.rounding::numeric, 0
                       ) AS opening_inventory
                FROM opening_baseline b
                JOIN report_products p ON p.id = b.product_id
                JOIN uom_uom base_uom ON base_uom.id = p.uom_id
                LEFT JOIN uom_uom inventory_uom ON inventory_uom.id = p.inventory_uom_id
            ),
            daily AS (
                SELECT m.move_date,
                       m.location_id,
                       m.product_id,
                       SUM(CASE WHEN m.is_in THEN m.base_qty ELSE 0 END) AS inbound_base,
                       SUM(CASE WHEN m.is_in THEN m.inventory_qty ELSE 0 END) AS inbound_inventory,
                       SUM(CASE WHEN NOT m.is_in THEN m.base_qty ELSE 0 END) AS outbound_base,
                       SUM(CASE WHEN NOT m.is_in THEN m.inventory_qty ELSE 0 END) AS outbound_inventory,
                       SUM(CASE WHEN m.is_in AND spt.code = 'incoming' AND COALESCE(pst.is_local, FALSE)
                                   THEN m.base_qty ELSE 0 END) AS grn_local_base,
                       SUM(CASE WHEN m.is_in AND spt.code = 'incoming' AND COALESCE(pst.is_foreign, FALSE)
                                THEN m.base_qty ELSE 0 END) AS grn_oversea_base,
                       SUM(CASE WHEN m.is_in AND sp.stock_sale_return_id IS NOT NULL
                                THEN m.base_qty ELSE 0 END) AS sale_return_base,
                       SUM(CASE WHEN m.is_in AND spt.code = 'internal'
                                AND NOT COALESCE(mrt.is_production_sub_con, FALSE)
                                AND NOT COALESCE(mrt.is_service_sub_con, FALSE)
                                THEN m.base_qty ELSE 0 END) AS warehouse_transfer_in_base,
                       SUM(CASE WHEN m.is_in 
                       --AND sl_dest.is_subcontracting_location 
                                AND COALESCE(mrt.is_production_sub_con, FALSE)
                               THEN m.base_qty ELSE 0 END) AS production_subcon_in_base,
                       SUM(CASE WHEN m.is_in 
                       --AND sl_dest.is_subcontracting_location 
                                AND COALESCE(mrt.is_service_sub_con, FALSE)
                                THEN m.base_qty ELSE 0 END) AS service_subcon_in_base,
                       SUM(CASE WHEN m.is_in AND COALESCE(sm.is_inventory, FALSE)
                                THEN m.base_qty ELSE 0 END) AS adjustment_in_base,
                       SUM(CASE WHEN NOT m.is_in AND sp.stock_sale_return_id IS NULL
                                   AND sm.sale_line_id IS NOT NULL
                                THEN m.base_qty ELSE 0 END) AS delivery_order_base,
                       SUM(CASE WHEN NOT m.is_in AND sp.stock_return_id IS NOT NULL
                                THEN m.base_qty ELSE 0 END) AS purchase_return_base,
                       SUM(CASE WHEN NOT m.is_in AND spt.code = 'internal'
                                AND NOT COALESCE(mrt.is_production_sub_con, FALSE)
                                AND NOT COALESCE(mrt.is_service_sub_con, FALSE)
                                THEN m.base_qty ELSE 0 END) AS warehouse_transfer_out_base,
                       SUM(CASE WHEN NOT m.is_in 
                       --AND sl_src.is_subcontracting_location
                                    AND COALESCE(mrt.is_production_sub_con, FALSE)
                                THEN m.base_qty ELSE 0 END) AS production_subcon_out_base,
                       SUM(CASE WHEN NOT m.is_in 
                       --AND sl_src.is_subcontracting_location
                                    AND COALESCE(mrt.is_service_sub_con, FALSE)
                                THEN m.base_qty ELSE 0 END) AS service_subcon_out_base,
                       SUM(CASE WHEN NOT m.is_in AND sm.usage_line_id IS NOT NULL
                               THEN m.base_qty ELSE 0 END) AS material_usage_base,
                       SUM(CASE WHEN NOT m.is_in AND COALESCE(sm.is_inventory, FALSE)
                                THEN m.base_qty ELSE 0 END) AS adjustment_out_base
                FROM movement m
                JOIN stock_move sm ON sm.id = m.move_id
                LEFT JOIN stock_picking sp ON sp.id = sm.picking_id
                LEFT JOIN stock_picking_type spt ON spt.id = sp.picking_type_id
--                 LEFT JOIN stock_location sl_src ON sl_src.id = sm.location_id
--                 LEFT JOIN stock_location sl_dest ON sl_dest.id = sm.location_dest_id
                LEFT JOIN purchase_sequence_type pst ON pst.id = sp.purchase_sequence_type_id
                LEFT JOIN mr_request_type mrt ON mrt.id = sp.request_type_id
                WHERE m.move_date BETWEEN %(from_date)s AND %(to_date)s
                GROUP BY m.move_date, m.location_id, m.product_id
            ),
            report_pairs AS (
                SELECT location_id, product_id FROM opening
                WHERE %(is_transactions)s
                  AND (opening_base <> 0 OR opening_inventory <> 0)
                UNION
                SELECT location_id, product_id FROM daily
            ),
            report_dates AS (
                SELECT day::date AS move_date
                FROM generate_series(
                    %(from_date)s::timestamp, %(to_date)s::timestamp, INTERVAL '1 day'
                ) AS day
            ),
            daily_opening AS (
                SELECT rd.move_date, p.location_id, p.product_id,
                       COALESCE(o.opening_base, 0) + COALESCE(
                           SUM(d.inbound_base - d.outbound_base) OVER previous_days, 0
                       ) AS opening_base,
                       COALESCE(o.opening_inventory, 0) + COALESCE(
                           SUM(d.inbound_inventory - d.outbound_inventory) OVER previous_days, 0
                       ) AS opening_inventory
                FROM report_pairs p
                CROSS JOIN report_dates rd
                LEFT JOIN opening o USING (location_id, product_id)
                LEFT JOIN daily d USING (move_date, location_id, product_id)
                WINDOW previous_days AS (
                    PARTITION BY p.location_id, p.product_id ORDER BY rd.move_date
                    ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
                )
            )
            SELECT o.move_date,
                   o.product_id,
                   parent_loc.name AS location_parent_name,
                   wh.name AS plant_name,
                   ot.name AS order_type,
                   pgroup.short_name AS group_code,
                   pgroup.name AS group_name,
                   pc.name AS sub_name,
                   pgrade.name AS grade,
                   pt.size,
                   pcolor.name AS colour,
                   pbrand.name AS brand,
                   country.name->>'en_US' AS country,
                   pp.default_code AS material,
                   pt.name->>'en_US' AS material_description,
                   uom_base.display_name->>'en_US' AS base_uom,
                   o.opening_base AS opening_stock_base,
                   d.grn_local_base AS grn_local_qty,
                   d.grn_oversea_base AS grn_oversea_qty,
                   d.sale_return_base AS sale_return_qty,
                   d.adjustment_in_base AS physical_ground_adj_in_qty,
                   d.warehouse_transfer_in_base AS warehouse_transfer_in_qty,
                   d.production_subcon_in_base AS production_subcon_in_qty,
                   d.service_subcon_in_base AS service_subcon_in_qty,
                   COALESCE(d.inbound_base, 0) AS total_inbound_base_qty,
                   COALESCE(d.inbound_inventory, 0) AS total_inbound_inventory_qty,
                   d.material_usage_base AS material_usage_qty,
                   d.delivery_order_base AS do_qty,
                   d.purchase_return_base AS purchase_return_qty,
                   d.adjustment_out_base AS physical_ground_adj_out_qty,
                   d.warehouse_transfer_out_base AS warehouse_transfer_out_qty,
                   d.production_subcon_out_base AS production_subcon_out_qty,
                   d.service_subcon_out_base AS service_subcon_out_qty,
                   COALESCE(d.outbound_base, 0) AS total_outbound_base_qty,
                   COALESCE(d.outbound_inventory, 0) AS total_outbound_inventory_qty,
                   o.opening_base + COALESCE(d.inbound_base - d.outbound_base, 0) AS balance_base_qty,
                   o.opening_inventory + COALESCE(d.inbound_inventory - d.outbound_inventory, 0) AS balance_inventory_qty
            FROM daily_opening o
            LEFT JOIN daily d USING (move_date, location_id, product_id)
            LEFT JOIN stock_location loc ON loc.id = o.location_id
            LEFT JOIN stock_location parent_loc ON parent_loc.id = loc.location_id
            LEFT JOIN stock_warehouse wh ON wh.id = loc.warehouse_id
            LEFT JOIN product_product pp ON pp.id = o.product_id
            LEFT JOIN product_template pt ON pt.id = pp.product_tmpl_id
            LEFT JOIN product_category pc ON pc.id = pt.categ_id
            LEFT JOIN product_category pgroup ON pgroup.id = pc.parent_id
            LEFT JOIN order_type ot ON ot.id = pc.order_type
            LEFT JOIN product_grade pgrade ON pgrade.id = pt.product_grade
            LEFT JOIN product_color pcolor ON pcolor.id = pt.product_color
            LEFT JOIN product_brand pbrand ON pbrand.id = pt.brand_id
            LEFT JOIN uom_uom uom_base ON uom_base.id = pt.uom_id
            LEFT JOIN res_country country ON country.id = pt.country_of_origin
            WHERE d.move_date IS NOT NULL
               OR (%(is_transactions)s AND (o.opening_base <> 0 OR o.opening_inventory <> 0))
            ORDER BY o.move_date, loc.name, pp.default_code
        """
        # print(query)
        # print(params)
        self.env.cr.execute(query, params)
        records = self.env.cr.dictfetchall()
        products = self.env['product.product'].browse(
            list({rec['product_id'] for rec in records})
        )
        qty_formulas = {}
        for product in products:
            ref_uom = product.allow_uom_ids.filtered(
                lambda uom: uom.uom_type == 'reference'
            )
            other_uoms = product.allow_uom_ids.filtered(
                lambda uom: uom.uom_type != 'reference'
            )
            #base_uom = rec.get('base_uom') or product.uom_id.display_name
            qty_formulas[product.id] = (
                ', '.join(
                    f"{uom.ratio:.5f} {uom.display_name} per {ref_uom.display_name}"
                    for uom in other_uoms
                )
                if other_uoms
                else (
                    f"1.00000 {ref_uom.display_name} per {ref_uom.display_name}"
                    if ref_uom
                    else ''
                )
            )
        for rec in records:
            rec['qty_formula'] = qty_formulas[rec['product_id']]
        return records

    def _prepare_report_data(self):
        self.ensure_one()

        records = self.get_data()

        report_lines = []
        for rec in records:

            report_lines.append({
                'move_date': rec.get('move_date') or '',
                'location_parent_name': rec.get('location_parent_name') or '',
                'plant_name': rec.get('plant_name') or '',
                'order_type': rec.get('order_type') or '',
                'group_code': rec.get('group_code') or '',
                'group_name': rec.get('group_name') or '',
                'sub_name': rec.get('sub_name') or '',
                'grade': rec.get('grade') or '',
                'size': rec.get('size') or '',
                'colour': rec.get('colour') or '',
                'brand': rec.get('brand') or '',
                'country': rec.get('country') or '',
                'material': rec.get('material') or '',
                'material_description': rec.get('material_description') or '',
                'base_uom': rec.get('base_uom') or '',
                'opening': rec.get('opening_stock_base') or 0.0,
                'grn_local': rec.get('grn_local_qty') or 0.0,
                'grn_oversea': rec.get('grn_oversea_qty') or 0.0,
                'sale_return': rec.get('sale_return_qty') or 0.0,
                'physical_ground_adj_in': rec.get('physical_ground_adj_in_qty') or 0.0,
                'warehouse_transfer_in': rec.get('warehouse_transfer_in_qty') or 0.0,
                'production_subcon_in': rec.get('production_subcon_in_qty') or 0.0,
                'service_subcon_in': rec.get('service_subcon_in_qty') or 0.0,
                'total_inbound_base': rec.get('total_inbound_base_qty') or 0.0,
                'total_inbound_inventory': rec.get('total_inbound_inventory_qty') or 0.0,
                'material_usage': rec.get('material_usage_qty') or 0.0,
                'delivery_order': rec.get('do_qty') or 0.0,
                'purchase_return': rec.get('purchase_return_qty') or 0.0,
                'physical_ground_adj_out': rec.get('physical_ground_adj_out_qty') or 0.0,
                'warehouse_transfer_out': rec.get('warehouse_transfer_out_qty') or 0.0,
                'production_subcon_out': rec.get('production_subcon_out_qty') or 0.0,
                'service_subcon_out': rec.get('service_subcon_out_qty') or 0.0,
                # 'fixed_asset': 0.0,
                'total_outbound_base': rec.get('total_outbound_base_qty') or 0.0,
                'total_outbound_inventory': rec.get('total_outbound_inventory_qty') or 0.0,
                'balance_base': rec.get('balance_base_qty') or 0.0,
                'balance_inventory': rec.get('balance_inventory_qty') or 0.0,
                'qty_formula': rec.get('qty_formula') or '',

            })
        # print("report_lines",report_lines)
        return {
            'lines': report_lines,
            'count': len(report_lines),
        }

    def get_xlsx(self, response):
        records = self.get_data()
        excel = BytesIO()
        workbook = xlsxwriter.Workbook(excel, {'in_memory': True})
        sheet = workbook.add_worksheet('Daily Stock History Report')


        title_style = workbook.add_format({
            'font_name': 'Arial', 'font_size': 14, 'valign': 'vcenter',
            'align': 'center', 'bold': True,
        })
        header_style_gray = workbook.add_format({
            'font_name': 'Arial', 'font_size': 12, 'bold': True,
            'valign': 'vcenter', 'align': 'center', 'border': 1, 'bg_color': '#d3d3d3',
        })
        data_fmt = workbook.add_format({'border': 1, 'align': 'left', 'font_name': 'Arial'})
        num_fmt = workbook.add_format({'border': 1, 'align': 'right', 'num_format': '#,##0.00000', 'font_name': 'Arial'})
        bold_font = workbook.add_format({'bold': True, 'font_name': 'Arial'})

        sheet.set_column(0, 0, 10)  # Date
        sheet.set_column(1, 12, 20)
        sheet.set_column(13, 13, 30)  # Product Description
        sheet.set_column(14, 37, 20)

        sheet.set_row(0, 20)
        sheet.set_row(2, 20)
        sheet.set_row(3, 20)
        sheet.set_row(4, 30)

        sheet.merge_range(0, 0, 0, 36, 'Daily Stock History Report', title_style)

        from_str = self.from_date.strftime('%d-%m-%Y') if self.from_date else ''
        to_str = self.to_date.strftime('%d-%m-%Y') if self.to_date else ''

        sheet.write('A3', "From:", bold_font)
        sheet.write('B3', from_str, bold_font)
        sheet.write('A4', "To:", bold_font)
        sheet.write('B4', to_str, bold_font)

        sheet.merge_range(4, 16, 4, 24, 'Inbound', title_style)
        sheet.merge_range(4, 25, 4, 33, 'Outbound', title_style)

        sheet.write(5, 0, 'Date', header_style_gray)
        sheet.write(5, 1, 'Plant', header_style_gray)
        sheet.write(5, 2, 'Plant Name', header_style_gray)
        sheet.write(5, 3, 'Order Type', header_style_gray)
        sheet.write(5, 4, 'Group', header_style_gray)
        sheet.write(5, 5, 'Group Name', header_style_gray)
        sheet.write(5, 6, 'Sub Name', header_style_gray)
        sheet.write(5, 7, 'Grade', header_style_gray)
        sheet.write(5, 8, 'Size', header_style_gray)
        sheet.write(5, 9, 'Colour', header_style_gray)
        sheet.write(5, 10, 'Brand', header_style_gray)
        sheet.write(5, 11, 'Country', header_style_gray)
        sheet.write(5, 12, 'Material', header_style_gray)
        sheet.write(5, 13, 'Material description', header_style_gray)
        sheet.write(5, 14, 'Base UOM', header_style_gray)
        sheet.write(5, 15, 'Opening Stock', header_style_gray)
        sheet.write(5, 16, 'GRN-Local', header_style_gray)
        sheet.write(5, 17, 'GRN-Oversea', header_style_gray)
        sheet.write(5, 18, 'Sale Return', header_style_gray)
        sheet.write(5, 19, 'Physical + Ground Adj(IN)', header_style_gray)
        sheet.write(5, 20, 'Warehouse Transfer IN', header_style_gray)
        sheet.write(5, 21, 'Production -Sub Con In', header_style_gray)
        sheet.write(5, 22, 'Service -Sub Con In', header_style_gray)
        sheet.write(5, 23, 'Total Inbound(Base)', header_style_gray)
        sheet.write(5, 24, 'Total Inbound(Inventory)', header_style_gray)
        sheet.write(5, 25, 'Material Usage', header_style_gray)
        sheet.write(5, 26, 'DO', header_style_gray)
        sheet.write(5, 27, 'Purchase Return', header_style_gray)
        sheet.write(5, 28, 'Physical + Ground Adj(Out)', header_style_gray)
        sheet.write(5, 29, 'Warehouse Transfer Out', header_style_gray)
        sheet.write(5, 30, 'Production -Sub Con Out', header_style_gray)
        sheet.write(5, 31, 'Service -Sub Con Out', header_style_gray)
        # sheet.write(5, 32, 'Fixed Asset', header_style_gray)
        sheet.write(5, 32, 'Total Outbound(Base)', header_style_gray)
        sheet.write(5, 33, 'Total Outbound(Inventory)', header_style_gray)
        sheet.write(5, 34, 'Balance (Base)', header_style_gray)
        sheet.write(5, 35, 'Balance (Inventory)', header_style_gray)
        sheet.write(5, 36, 'Tero: I Nos per Ton', header_style_gray)

        row = 6
        # running_balances = {}

        for rec in records:
            sheet.write(row, 0, rec['move_date'].strftime('%d/%m/%Y'), data_fmt)
            sheet.write(row, 1, rec['location_parent_name'] or '', data_fmt)
            sheet.write(row, 2, rec['plant_name'] or '', data_fmt)
            sheet.write(row, 3, rec['order_type'] or '', data_fmt)
            sheet.write(row, 4, rec['group_code'] or '', data_fmt)
            sheet.write(row, 5, rec['group_name'] or '', data_fmt)
            sheet.write(row, 6, rec['sub_name'] or '', data_fmt)
            sheet.write(row, 7, rec['grade'] or '', data_fmt)
            sheet.write(row, 8, rec['size'] or '', data_fmt)
            sheet.write(row, 9, rec['colour'] or '', data_fmt)
            sheet.write(row, 10, rec['brand'] or '', data_fmt)
            sheet.write(row, 11, rec['country'] or '', data_fmt)
            sheet.write(row, 12, rec['material'] or '', data_fmt)
            sheet.write(row, 13, rec['material_description'] or '', data_fmt)
            sheet.write(row, 14, rec['base_uom'] or '', data_fmt)
            sheet.write(row, 15, rec['opening_stock_base'] or 0.0, num_fmt)
            sheet.write(row, 16, rec['grn_local_qty'] or 0.0, num_fmt)
            sheet.write(row, 17, rec['grn_oversea_qty'] or 0.0, num_fmt)
            sheet.write(row, 18, rec['sale_return_qty'] or 0.0, num_fmt)
            sheet.write(row, 19, rec['physical_ground_adj_in_qty'] or 0.0, num_fmt)
            sheet.write(row, 20, rec['warehouse_transfer_in_qty'] or 0.0, num_fmt)
            sheet.write(row, 21, rec['production_subcon_in_qty'] or 0.0, num_fmt)
            sheet.write(row, 22, rec['service_subcon_in_qty'] or 0.0, num_fmt)
            sheet.write(row, 23, rec['total_inbound_base_qty'] or 0.0, num_fmt)
            sheet.write(row, 24, rec['total_inbound_inventory_qty'] or 0.0, num_fmt)
            sheet.write(row, 25, rec['material_usage_qty'] or 0.0, num_fmt)
            sheet.write(row, 26, rec['do_qty'] or 0.0, num_fmt)
            sheet.write(row, 27, rec['purchase_return_qty'] or 0.0, num_fmt)
            sheet.write(row, 28, rec['physical_ground_adj_out_qty'] or 0.0, num_fmt)
            sheet.write(row, 29, rec['warehouse_transfer_out_qty'] or 0.0, num_fmt)
            sheet.write(row, 30, rec['production_subcon_out_qty'] or 0.0, num_fmt)
            sheet.write(row, 31, rec['service_subcon_out_qty'] or 0.0, num_fmt)
            # sheet.write(row, 32, 0.0, num_fmt)
            sheet.write(row, 32, rec['total_outbound_base_qty'] or 0.0, num_fmt)
            sheet.write(row, 33, rec['total_outbound_inventory_qty'] or 0.0, num_fmt)
            sheet.write(row, 34, rec['balance_base_qty'] or 0.0, num_fmt)
            sheet.write(row, 35, rec['balance_inventory_qty'] or 0.0, num_fmt)
            sheet.write(row, 36, rec.get('qty_formula') or '', data_fmt)
            row += 1

        workbook.close()
        excel.seek(0)
        response.stream.write(excel.read())
        excel.close()
