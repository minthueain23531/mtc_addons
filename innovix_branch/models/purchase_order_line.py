from odoo import api, fields, models, _
from odoo.exceptions import UserError


class PurchaseOrderLine(models.Model):
    _inherit = "purchase.order.line"

    generate_packing_qty = fields.Float('Packed Qty', digits='Product Unit of Measure', default=0.0)
    pack_uom = fields.Many2one(
        'uom.uom',
        string='Pack UOM',
        domain="[('category_id', '=', product_uom_category_id), ('id', 'in', allow_uom_ids)]",
    )
    available_generate_packing_qty = fields.Float(
        'Packing Remaining Qty',
        digits='Product Unit of Measure',
        compute='_compute_available_generate_packing_qty',
    )
    not_allow_generate_packing_qty = fields.Boolean(
        compute='_compute_not_allow_generate_packing_qty'
    )

    @api.depends('product_qty', 'done_packing_qty')
    def _compute_available_generate_packing_qty(self):
        for rec in self:
            rec.available_generate_packing_qty = (rec.product_qty or 0.0) - (rec.done_packing_qty or 0.0)

    def _not_allow_generate(self):
        self.ensure_one()
        max_generate_qty = (self.available_generate_packing_qty or 0.0) + (self.tolerance_amt or 0.0)
        return bool(self.display_type) or not self.product_id or self.product_id.type == 'service' or max_generate_qty <= 0.0

    @api.depends('display_type', 'product_id', 'available_generate_packing_qty', 'tolerance_amt')
    def _compute_not_allow_generate_packing_qty(self):
        for rec in self:
            rec.not_allow_generate_packing_qty = rec._not_allow_generate()

    def _get_default_pack_uom(self):
        self.ensure_one()
        if not self.product_id:
            return False
        return self.product_uom or self.product_id.uom_id


    @api.onchange('product_id', 'product_qty', 'product_uom', 'done_packing_qty')
    def _onchange_generate_packing_qty_default(self):
        for rec in self:
            if rec.product_id and rec.product_uom and not rec.pack_uom:
                rec.pack_uom = rec._get_default_pack_uom()
            if rec.product_id and rec.product_uom and not rec.generate_packing_qty:
                rec.generate_packing_qty = rec.available_generate_packing_qty

    @api.onchange('pack_uom')
    def _onchange_pack_uom(self):
        for rec in self:
            if not rec.product_id or not rec.product_uom or not rec.pack_uom:
                continue
            rec.generate_packing_qty = rec.product_uom._compute_quantity(
                rec.available_generate_packing_qty or 0.0,
                rec.pack_uom,
                rounding_method='HALF-UP',
            )

    @api.onchange('generate_packing_qty')
    def _onchange_generate_packing_qty(self):
        for rec in self:
            if rec.generate_packing_qty < 0.0:
                raise UserError(_('Packed quantity cannot be negative.'))

            max_generate_qty = (rec.available_generate_packing_qty or 0.0) + (rec.tolerance_amt or 0.0)
            pack_uom = rec.pack_uom or rec.product_uom
            max_generate_qty_in_pack_uom = rec.product_uom._compute_quantity(
                max_generate_qty,
                pack_uom,
                rounding_method='HALF-UP',
            ) if rec.product_uom and pack_uom else max_generate_qty
            if rec.generate_packing_qty > max_generate_qty_in_pack_uom:
                raise UserError(_(
                    "Packed quantity cannot exceed the remaining quantity plus tolerance.\n"
                    "Remaining: %(remaining).4f %(uom)s\n"
                    "Tolerance: %(tolerance).4f %(uom)s"
                ) % {
                    'remaining': rec.product_uom._compute_quantity(
                        rec.available_generate_packing_qty or 0.0,
                        pack_uom,
                        rounding_method='HALF-UP',
                    ) if rec.product_uom and pack_uom else (rec.available_generate_packing_qty or 0.0),
                    'tolerance': rec.product_uom._compute_quantity(
                        rec.tolerance_amt or 0.0,
                        pack_uom,
                        rounding_method='HALF-UP',
                    ) if rec.product_uom and pack_uom else (rec.tolerance_amt or 0.0),
                    'uom': pack_uom.name if pack_uom else '',
                })
