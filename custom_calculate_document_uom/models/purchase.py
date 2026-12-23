from odoo import models, fields, api, _
from odoo.exceptions import ValidationError, UserError, AccessError
from odoo.addons.custom_calculate_document_uom.calculate_ground_qty import calculate_ground_qty
from collections import defaultdict
from odoo.tools.float_utils import float_repr


class PurchaseOrder(models.Model):
    _inherit = "purchase.order"

    total_qty_by_base = fields.Text(
        string="Base Qty (total)",
        compute="_compute_total_qty_by_base",
        readonly=True,
        store=False,
    )

    @api.depends("order_line.base_qty", "order_line.base_uom_name")
    def _compute_total_qty_by_base(self):
        for record in self:
            totals = defaultdict(float)
            for line in record.order_line:
                if line.base_uom_name:
                    totals[line.base_uom_name] += line.base_qty
            precision = self.env['decimal.precision'].precision_get(
                'Product Unit of Measure'
            )
            record.total_qty_by_base = ", ".join(
                f"{float_repr(base_qty, precision)} {base_uom}"
                for base_uom, base_qty in totals.items()
            )


class PurchaseOrderLine(models.Model):
    _inherit = "purchase.order.line"

    base_uom_name = fields.Char('Base UOM', compute='_compute_base_uom', store=True)
    base_qty = fields.Float('Base Qty', compute='_compute_base_qty', digits='Product Unit of Measure', default=1, store=True)
    ground_qty = fields.Char('Inventory Qty', store=True, compute='_compute_ground_qty')
    is_foc = fields.Boolean(string='FOC', default=False)

    @api.constrains('is_foc', 'price_unit')
    def _check_price_unit(self):
        for rec in self:
            if not rec.is_foc and rec.price_unit == 0.0:
                raise ValidationError(_('Unit Price cannot be zero'))

    @api.onchange('is_foc', 'price_unit')
    def _onchange_unit_price(self):
        for line in self:
            if line.is_foc:
                line.price_unit = 0.0


    @api.depends('product_id', 'product_qty', 'product_uom')
    def _compute_ground_qty(self):
        for rec in self:
            rec.ground_qty = calculate_ground_qty(rec, rec.product_id, rec.product_qty, rec.product_uom)
            # allowed = rec.product_id.product_tmpl_id.allow_uom_ids
            # if not allowed:
            #     rec.ground_qty = 0
            #     continue
            # base_uom = allowed[0]
            # if rec.product_uom == base_uom:
            #     target_uom = rec.product_id.uom_id
            # else:
            #     target_uom = base_uom
            #
            # rec.ground_qty = rec.product_uom._compute_quantity(
            #     rec.product_qty,
            #     target_uom
            # )

    @api.depends('product_uom')
    def _compute_base_uom(self):
        for rec in self:
            rec.base_uom_name = rec.product_id.uom_id.display_name

    @api.depends('product_qty', 'product_uom')
    def _compute_base_qty(self):
        for rec in self:
            amount = rec.product_uom._compute_quantity(rec.product_qty, rec.product_id.uom_id, rounding_method='HALF-UP')
            rec.base_qty = amount
