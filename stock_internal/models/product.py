from odoo import models, fields, api, _


class Product(models.Model):
    _inherit = "product.product"

    warehouse_id = fields.Many2one(
        'stock.warehouse',
        string='Warehouse',
        compute='_compute_warehouse_id',
    )

    def get_stock_balance_qty(self, location_id, lot_ids=None, package_id=None, owner_id=None, to_uom=None):
        product_id = self
        product_id.check_access_rights('read')
        product_id.check_access_rule('read')

        location_id = self.env['stock.location'].browse(location_id)
        to_uom = self.env['uom.uom'].browse(to_uom)
        quants = self.env['stock.quant']
        if lot_ids:
            for lot_id in lot_ids:
                quants += self.env['stock.quant']._gather(product_id, location_id, lot_id=lot_id)
        else:
            quants = self.env['stock.quant']._gather(product_id, location_id, lot_id=None)
        if lot_ids:
            quants = quants.filtered(lambda q: q.lot_id in lot_ids.ids)
        theoretical_quantity = sum([quant.quantity for quant in quants])
        if to_uom and product_id.uom_id != to_uom:
            theoretical_quantity = product_id.uom_id._compute_quantity(theoretical_quantity, to_uom, rounding_method='HALF-UP')
        return theoretical_quantity

    @api.depends_context('warehouse_id')
    def _compute_warehouse_id(self):
        warehouse_id = self.env.context.get('warehouse_id')
        warehouse = self.env['stock.warehouse'].browse(
            warehouse_id
        ).exists() if warehouse_id else False

        for product in self:
            product.warehouse_id = warehouse