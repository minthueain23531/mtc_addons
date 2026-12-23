from collections import defaultdict
from datetime import datetime, time, timedelta
from io import BytesIO
from operator import itemgetter

import pytz
import xlsxwriter

from odoo import _, api, fields, models
from odoo.exceptions import AccessError
from odoo.osv import expression


class MonthlyStockReportWizard(models.TransientModel):
    _name = 'monthly.stock.report.wizard'
    _description = 'Monthly Stock Report Wizard'

    month = fields.Date(string='Month & Year', required=True,
                        default=lambda self: fields.Date.context_today(self).replace(day=1))
    company_id = fields.Many2one('res.company', required=True, readonly=True,
                                 default=lambda self: self.env.company)
    main_category_id = fields.Many2one('product.category', domain=[('parent_id', '=', False)])
    group_category_id = fields.Many2one('product.category')
    sub_category_id = fields.Many2one('product.category')
    product_ids = fields.Many2many('product.product', string='Products')
    warehouse_ids = fields.Many2many('stock.warehouse', string='Warehouses', check_company=True)

    @api.onchange('main_category_id')
    def _onchange_main_category_id(self):
        self.group_category_id = False
        self.sub_category_id = False

    @api.onchange('group_category_id')
    def _onchange_group_category_id(self):
        self.sub_category_id = False

    def action_preview(self):
        self.ensure_one()
        self.check_access('read')
        return {'type': 'ir.actions.act_url', 'url': f'/monthly_stock_report/{self.id}/preview', 'target': 'new'}

    def action_print_xlsx(self):
        self.ensure_one()
        self.check_access('read')
        return {'type': 'ir.actions.act_url', 'url': f'/monthly_stock_report/{self.id}/xlsx', 'target': 'download'}

    def _get_report(self):
        self.ensure_one()
        self.check_access('read')
        if self.company_id not in self.env.companies:
            raise AccessError(_("You do not have access to the company selected for this report."))

        first = fields.Date.start_of(self.month, 'month')
        last = fields.Date.end_of(self.month, 'month')
        timezone = pytz.timezone(self.env.user.tz or 'UTC')

        def utc_midnight(day):
            local = timezone.localize(datetime.combine(day, time.min))
            return local.astimezone(pytz.UTC).replace(tzinfo=None)

        warehouse_domain = [('company_id', '=', self.company_id.id)]
        if self.warehouse_ids:
            warehouse_domain.append(('id', 'in', self.warehouse_ids.ids))
        warehouses = self.env['stock.warehouse'].search(warehouse_domain)
        locations = self.env['stock.location'].with_context(active_test=False).search([
            ('warehouse_id', 'in', warehouses.ids),
            ('usage', '=', 'internal'),
            ('company_id', 'in', [False, self.company_id.id]),
        ])
        warehouse_by_location = {loc.id: loc.warehouse_id.id for loc in locations}
        moves = self.env['stock.move.line']
        domain = [
            ('state', '=', 'done'),
            ('company_id', '=', self.company_id.id),
            '|', ('location_id', 'in', locations.ids), ('location_dest_id', 'in', locations.ids),
        ]
        if self.product_ids:
            domain.append(('product_id', 'in', self.product_ids.ids))
        categories = self.main_category_id | self.group_category_id | self.sub_category_id
        domain = expression.AND([domain, *[
            [('product_id.categ_id', 'child_of', category.id)] for category in categories
        ]])

        # Opening uses the completed movement history, including posted opening
        # inventory adjustments. The current stock.quant balance is not a baseline.
        totals = defaultdict(lambda: [0.0] * 6)
        period_start = utc_midnight(first)
        period_end = utc_midnight(last + timedelta(days=1))
        for date_domain, opening in [
            ([('date', '<', period_start)], True),
            ([('date', '>=', period_start), ('date', '<', period_end)], False),
        ]:
            groups = moves._read_group(
                expression.AND([domain, date_domain]),
                ['product_id', 'location_id', 'location_dest_id'],
                ['quantity_product_uom:sum', 'inventory_qty:sum'],
            )
            for product, source, destination, base, inventory in groups:
                source_warehouse = warehouse_by_location.get(source.id)
                destination_warehouse = warehouse_by_location.get(destination.id)
                if source_warehouse == destination_warehouse:
                    continue
                for warehouse, sign in ((source_warehouse, -1), (destination_warehouse, 1)):
                    if not warehouse:
                        continue
                    values = totals[product.id, warehouse]
                    offset = 0 if opening else (2 if sign > 0 else 4)
                    values[offset] += sign * (base or 0)
                    values[offset + 1] += sign * (inventory or 0)

        products = {product.id: product for product in self.env['product.product'].with_context(
            active_test=False).browse(sorted({product_id for product_id, _warehouse_id in totals}))}
        warehouse_codes = {warehouse.id: warehouse.code for warehouse in warehouses}
        rows = []
        for (product_id, warehouse_id), values in totals.items():
            product = products[product_id]
            sub = product.categ_id
            group = sub.parent_id
            main = group.parent_id
            if not main:
                # Keep shallower category trees in their actual columns.
                main, group, sub = (group, sub, self.env['product.category']) if group else (
                    sub, self.env['product.category'], self.env['product.category'])
            before_base, before_inv, receipt_base, receipt_inv, issue_base, issue_inv = values
            rows.append((
                first, last, product.default_code or '', product.name,
                main.name or '', main.code or '', group.name or '', group.code or '',
                sub.name or '', sub.code or '', warehouse_codes[warehouse_id],
                product.uom_id.name, *values,
                before_base + receipt_base + issue_base, before_inv + receipt_inv + issue_inv,
            ))
        rows.sort(key=itemgetter(10, 2, 3))
        return {
            'from_date': first,
            'to_date': last,
            'rows': rows,
            'precision': self.env['decimal.precision'].precision_get('Product Unit of Measure'),
            'dimension_headers': [
                _('From Date'), _('To Date'), _('Material'), _('Material description'),
                _('Main'), _('Main Short Code'), _('Group'), _('Group Short Code'),
                _('Sub'), _('Sub Short Code'), _('Plant'), _('Base UOM'),
            ],
            'quantity_groups': [_('Opening Qty'), _('Total Receipt Qty'), _('Total Issue Qty'), _('Closing Qty')],
            'quantity_headers': [_('Base Qty'), _('INV Qty')],
        }

    def _xlsx(self, report):
        stream = BytesIO()
        with xlsxwriter.Workbook(stream, {
            'constant_memory': True, 'strings_to_formulas': False, 'strings_to_urls': False,
        }) as workbook:
            sheet = workbook.add_worksheet(_('Monthly Stock Report'))
            title = workbook.add_format({'bold': True, 'font_size': 12})
            body = workbook.add_format({'font_size': 10})
            header = workbook.add_format({'bold': True, 'font_size': 10, 'bg_color': '#E7EBF2', 'border': 1, 'align': 'center'})
            date_format = workbook.add_format({'font_size': 10, 'num_format': 'dd.mm.yyyy'})
            precision = report['precision']
            quantity_format = workbook.add_format({'font_size': 10, 'num_format': '#,##0' + ('.' + '#' * precision if precision else '')})
            sheet.merge_range('A1:T1', _('Monthly Stock Report'), title)
            sheet.write('A3', _('From'), body)
            sheet.write('B3', report['from_date'], date_format)
            sheet.write('A4', _('To'), body)
            sheet.write('B4', report['to_date'], date_format)
            for index, label in enumerate(report['quantity_groups']):
                column = len(report['dimension_headers']) + 2 * index
                sheet.merge_range(6, column, 6, column + 1, label, header)
            headers = report['dimension_headers'] + report['quantity_headers'] * len(report['quantity_groups'])
            sheet.write_row(7, 0, headers, header)
            for index, row in enumerate(report['rows'], start=8):
                sheet.write_row(index, 0, row[:2], date_format)
                sheet.write_row(index, 2, row[2:12], body)
                sheet.write_row(index, 12, row[12:], quantity_format)
            sheet.set_column('A:C', 15)
            sheet.set_column('D:D', 48)
            sheet.set_column('E:J', 18)
            sheet.set_column('K:L', 12)
            sheet.set_column('M:T', 16)
            sheet.freeze_panes(8, 4)
            sheet.autofilter(7, 0, 7 + len(report['rows']), 19)
        return stream.getvalue()
