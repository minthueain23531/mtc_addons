from odoo import models, fields, api, _
from odoo.exceptions import ValidationError
from odoo.tools.float_utils import float_compare, float_is_zero, float_round


class StockMoveLine(models.Model):
    _inherit = "stock.move.line"

    total_meter = fields.Float(string='Total Meter', digits='Product Unit of Measure', default=0.0)
    meter_pr_mt = fields.Float(string='Meter/MT', digits='Product Unit of Measure', default=0.0)
    total_ft = fields.Float(string='Total Ft', digits='Product Unit of Measure', default=0.0)
    ft_per_mt = fields.Float(string='Ft/MT', digits='Product Unit of Measure', default=0.0)

    @api.constrains('quantity', 'product_uom_id')
    def _check_insufficient_stock(self):
        for move in self:

            if move.product_id.type != 'consu' or move.location_id.usage not in ['internal'] or move.location_id.is_subcontracting_location or move.state in ['done', 'cancel'] or not move.picking_id:
                continue
            available_qty = self.env['stock.quant']._get_available_quantity(
                move.product_id,
                move.location_id,
                lot_id=move.lot_id,
            )
            usage_qty = move.product_uom_id._compute_quantity(move.quantity, move.product_id.uom_id, rounding_method='HALF-UP')
            precision = self.env['decimal.precision'].precision_get('Product Unit of Measure')
            # if usage_qty > available_qty:
            if not float_compare(available_qty, usage_qty, precision_digits=precision) >= 0:
                raise ValidationError(_(
                    "Insufficient stock for %s\nAvailable: %s, Required: %s"
                ) % (
                    move.product_id.display_name,
                    available_qty,
                    usage_qty
                ))

    # Unfortunately, we overwrote a function from the base addon.
    #
    # Root cause:
    # - Base UoM: Ton
    # - Secondary UoM: Nos
    #   (Conversion: 1 Ton = 100 Nos)
    #   (Rounding: Ton = 0.00001, Nos = 1)
    #
    # When creating a stock move using the secondary UoM, Odoo uses the
    # rounding precision of the move line’s UoM.
    #
    # As a result, when the quantity is 0.001 (or any value below 1),
    # Odoo rounds it down to 0, so the on-hand quantity is not updated.
    #
    # To fix this, I changed the rounding precision to use
    # `self.product_id.uom_id.rounding` instead.
    # See line 32 for the change.
    def _synchronize_quant(self, quantity, location, action="available", in_date=False, **quants_value):
        """ quantity should be express in product's UoM"""
        lot = quants_value.get('lot', self.lot_id)
        package = quants_value.get('package', self.package_id)
        owner = quants_value.get('owner', self.owner_id)
        available_qty = 0
        if not self.product_id.is_storable or float_is_zero(quantity, precision_rounding=self.product_id.uom_id.rounding):
            return 0, False
        if action == "available":
            available_qty, in_date = self.env['stock.quant']._update_available_quantity(self.product_id, location, quantity, lot_id=lot, package_id=package, owner_id=owner, in_date=in_date)
        elif action == "reserved" and not self.move_id._should_bypass_reservation(location):
            self.env['stock.quant']._update_reserved_quantity(self.product_id, location, quantity, lot_id=lot, package_id=package, owner_id=owner)
        print ("available_qty....", available_qty)
        if available_qty < 0 and lot:
            # see if we can compensate the negative quants with some untracked quants
            untracked_qty = self.env['stock.quant']._get_available_quantity(self.product_id, location, lot_id=False, package_id=package, owner_id=owner, strict=True)
            if not untracked_qty:
                return available_qty, in_date
            taken_from_untracked_qty = min(untracked_qty, abs(quantity))
            self.env['stock.quant']._update_available_quantity(self.product_id, location, -taken_from_untracked_qty, lot_id=False, package_id=package, owner_id=owner, in_date=in_date)
            self.env['stock.quant']._update_available_quantity(self.product_id, location, taken_from_untracked_qty, lot_id=lot, package_id=package, owner_id=owner, in_date=in_date)
        return available_qty, in_date
