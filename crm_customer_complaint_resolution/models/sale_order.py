from odoo import models, fields, api, _

class SaleOrder(models.Model):
    _inherit = 'sale.order'

    has_done_delivery = fields.Boolean(
        string='Has Done Delivery',
        compute='_compute_has_done_delivery',
        store=True,
    )

    @api.depends('picking_ids.state')
    def _compute_has_done_delivery(self):
        for order in self:
            order.has_done_delivery = any(
                picking.state == 'done'
                for picking in order.picking_ids
            )