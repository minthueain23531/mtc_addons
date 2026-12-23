from io import BytesIO
import xlsxwriter
from odoo import models, fields, api, _
from datetime import date, timedelta


class StockLedgerReportWizard(models.TransientModel):
    _name = 'daily.stock.report.wizard'
    _description = 'Daily Stock Card Report Wizard'

    from_date = fields.Date(string='From Date', required=True, default=lambda self: date.today().replace(day=1))
    to_date = fields.Date(string='To Date', required=True, default=fields.Date.context_today)
    location_ids = fields.Many2many('stock.location', string='Locations', domain=[('usage', '=', 'internal')])
    filter_product_ids = fields.Many2many('product.product', string='Products')
    location_ids = fields.Many2many('stock.location', string='Locations', domain=[('usage', '=', 'internal')])

    category_id = fields.Many2one('product.category', string="Main Category", domain=[('parent_id', '=', False)])
    group_category_id = fields.Many2one('product.category', string="Group Category")
    sub_category_id = fields.Many2one('product.category', string="Sub Category")

    group_category_domain = fields.Char(compute='_compute_group_category_domain', readonly=True)
    sub_category_domain = fields.Char(compute='_compute_sub_category_domain', readonly=True)
    transaction = fields.Boolean(string="Transaction")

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

    def get_data(self):
        params = {'from_date': self.from_date, 'to_date': self.to_date}
        conditions = ""

        if self.filter_product_ids:
            conditions += " AND sml.product_id IN %(product_ids)s"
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

        params['locs'] = tuple(loc_ids)
        conditions += " AND (sml.location_id IN %(locs)s OR sml.location_dest_id IN %(locs)s)"

        query = f"""
            SELECT 
                sml.date::date as move_date,
                l1.name as main_category,
                l2.name as group_category,
                pc.name as sub_category,
                pp.default_code as code,
                pt.name->>'en_US' as description,
                slot.name as lot_no,
                SUM(CASE WHEN sml.location_dest_id IN %(locs)s THEN sml.inventory_qty ELSE 0 END) as qty_in,
                SUM(CASE WHEN sml.location_id IN %(locs)s THEN sml.inventory_qty ELSE 0 END) as qty_out
            FROM stock_move_line sml
            JOIN product_product pp ON sml.product_id = pp.id
            JOIN product_template pt ON pp.product_tmpl_id = pt.id
            JOIN product_category pc ON pt.categ_id = pc.id
            LEFT JOIN product_category l2 ON pc.parent_id = l2.id
            LEFT JOIN product_category l1 ON l2.parent_id = l1.id
            LEFT JOIN stock_location sl_src ON sml.location_id = sl_src.id
            LEFT JOIN stock_location sl_dest ON sml.location_dest_id = sl_dest.id
            LEFT JOIN stock_lot slot ON sml.lot_id = slot.id
            WHERE sml.state = 'done'
            AND sml.date::date BETWEEN %(from_date)s AND %(to_date)s
            {conditions}
            GROUP BY 
                sml.date::date, l1.name, l2.name, pc.name, 
                pp.default_code, pt.name, slot.name
            ORDER BY move_date ASC, code ASC
        """
        self.env.cr.execute(query, params)
        return self.env.cr.dictfetchall()

    def _prepare_report_data(self):
        self.ensure_one()

        records = self.get_data()

        report_lines = []
        running_balances = {}

        for rec in records:

            prod_key = rec['code'] or rec['description']

            if prod_key not in running_balances:
                running_balances[prod_key] = 0.0

            opening = running_balances[prod_key]

            qty_in = rec.get('qty_in') or 0.0
            qty_out = rec.get('qty_out') or 0.0

            balance = opening + qty_in - qty_out

            running_balances[prod_key] = balance

            report_lines.append({
                'move_date': rec.get('move_date') or '',
                'main_category': rec.get('main_category') or '',
                'group_category': rec.get('group_category') or '',
                'sub_category': rec.get('sub_category') or '',
                'code': rec.get('code') or '',
                'description': rec.get('description') or '',
                'lot_no': rec.get('lot_no') or '',
                'opening': opening,
                'qty_in': qty_in,
                'qty_out': qty_out,
                'balance': balance,
            })

        return {
            'lines': report_lines,
            'count': len(report_lines),
        }

    def get_xlsx(self, response):
        records = self.get_data()
        excel = BytesIO()
        workbook = xlsxwriter.Workbook(excel, {'in_memory': True})
        sheet = workbook.add_worksheet('Stock Card Report')


        title_style = workbook.add_format({
            'font_name': 'Arial', 'font_size': 14, 'valign': 'vcenter',
            'align': 'center', 'bold': True,
        })
        header_style_gray = workbook.add_format({
            'font_name': 'Arial', 'font_size': 12, 'bold': True,
            'valign': 'vcenter', 'align': 'center', 'border': 1, 'bg_color': '#d3d3d3',
        })
        data_fmt = workbook.add_format({'border': 1, 'align': 'left', 'font_name': 'Arial'})
        num_fmt = workbook.add_format({'border': 1, 'align': 'right', 'num_format': '#,##0.00', 'font_name': 'Arial'})
        bold_font = workbook.add_format({'bold': True, 'font_name': 'Arial'})


        sheet.set_column(0, 0, 15)  # Date
        sheet.set_column(1, 3, 20)  # Categories
        sheet.set_column(4, 4, 18)  # Stock Code
        sheet.set_column(5, 5, 45)  # Product Description
        sheet.set_column(6, 6, 20)  # Lot No
        sheet.set_column(7, 10, 12)  # Quantities



        sheet.merge_range(1, 0, 1, 10, 'Daily Stock Card Report', title_style)


        from_str = self.from_date.strftime('%d-%m-%Y') if self.from_date else ''
        to_str = self.to_date.strftime('%d-%m-%Y') if self.to_date else ''

        sheet.write('A4', f"From: {from_str}", bold_font)
        sheet.write('A5', f"To: {to_str}", bold_font)


        sheet.write(6, 0, 'Date', header_style_gray)
        sheet.write(6, 1, 'Main Category', header_style_gray)
        sheet.write(6, 2, 'Group Category', header_style_gray)
        sheet.write(6, 3, 'Sub Category', header_style_gray)
        sheet.write(6, 4, 'Stock Code', header_style_gray)
        sheet.write(6, 5, 'Product', header_style_gray)
        sheet.write(6, 6, 'Lot No.', header_style_gray)
        sheet.write(6, 7, 'Opening', header_style_gray)
        sheet.write(6, 8, 'In', header_style_gray)
        sheet.write(6, 9, 'Out', header_style_gray)
        sheet.write(6, 10, 'Balance', header_style_gray)

        row = 7
        running_balances = {}

        for rec in records:
            prod_key = rec['code'] or rec['description']
            if prod_key not in running_balances:
                running_balances[prod_key] = 0.0

            opening = running_balances[prod_key]
            balance = opening + rec['qty_in'] - rec['qty_out']
            running_balances[prod_key] = balance

            sheet.write(row, 0, str(rec['move_date']), data_fmt)
            sheet.write(row, 1, rec['main_category'] or '', data_fmt)
            sheet.write(row, 2, rec['group_category'] or '', data_fmt)
            sheet.write(row, 3, rec['sub_category'] or '', data_fmt)
            sheet.write(row, 4, rec['code'] or '', data_fmt)
            sheet.write(row, 5, rec['description'] or '', data_fmt)
            sheet.write(row, 6, rec['lot_no'] or '', data_fmt)
            sheet.write(row, 7, opening, num_fmt)
            sheet.write(row, 8, rec['qty_in'], num_fmt)
            sheet.write(row, 9, rec['qty_out'], num_fmt)
            sheet.write(row, 10, balance, num_fmt)
            row += 1

        workbook.close()
        excel.seek(0)
        response.stream.write(excel.read())
        excel.close()

    def print_excel(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_url',
            'url': '/daily_stock_report_wizard/download/excel?id=%s' % self.id,
            'target': 'new',
        }

    # Preview
    def action_preview(self):
        self.ensure_one()

        # Check whether report has data.
        self.get_data()

        return {
            'type': 'ir.actions.act_url',
            'url': '/daily_stock_report_wizard/preview?wizard_id=%s' % self.id,
            'target': 'new',
        }