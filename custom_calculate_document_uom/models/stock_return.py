from odoo import models, fields, api, _
from odoo.addons.custom_calculate_document_uom.calculate_ground_qty import calculate_ground_qty
from collections import defaultdict
from odoo.tools.float_utils import float_repr


class StockReturn(models.Model):
    _inherit = "stock.return"

    total_qty_by_base = fields.Text(
        string="Base Qty (total)",
        compute="_compute_total_qty_by_base",
        readonly=True,
        store=False,
    )

    @api.depends("return_line_ids.base_qty", "return_line_ids.base_uom_name")
    def _compute_total_qty_by_base(self):
        for record in self:
            totals = defaultdict(float)
            for line in record.return_line_ids:
                if line.base_uom_name:
                    totals[line.base_uom_name] += line.base_qty
            precision = self.env['decimal.precision'].precision_get('Product Unit of Measure')
            record.total_qty_by_base = ", ".join(
                f"{float_repr(base_qty, precision)} {base_uom}"
                for base_uom, base_qty in totals.items()
            )

class StockReturnLine(models.Model):
    _inherit = "stock.return.line"

    base_uom_name = fields.Char('Base UOM', compute='_compute_base_uom', store=True)
    base_qty = fields.Float('Base Qty', compute='_compute_base_qty', digits='Product Unit of Measure', default=1,
                            store=True)
    ground_qty = fields.Char('Inventory', store=True, compute='_compute_ground_qty')

    @api.depends('product_id', 'return_qty', 'uom_id')
    def _compute_ground_qty(self):
        for rec in self:
            rec.ground_qty = calculate_ground_qty(rec, rec.product_id, rec.return_qty, rec.uom_id)
            # allowed = rec.product_id.product_tmpl_id.allow_uom_ids
            # if not allowed:
            #     rec.ground_qty = 0
            #     continue
            # base_uom = allowed[0]
            # if rec.uom_id == base_uom:
            #     target_uom = rec.product_id.uom_id
            # else:
            #     target_uom = base_uom
            #
            # rec.ground_qty = rec.uom_id._compute_quantity(
            #     rec.return_qty,
            #     target_uom
            # )

    @api.depends('uom_id')
    def _compute_base_uom(self):
        for rec in self:
            rec.base_uom_name = rec.product_id.uom_id.display_name

    @api.depends('return_qty', 'uom_id')
    def _compute_base_qty(self):
        for rec in self:
            amount = rec.uom_id._compute_quantity(rec.return_qty, rec.product_id.uom_id, rounding_method='HALF-UP')
            rec.base_qty = amount
