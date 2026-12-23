from odoo import models, fields, api, _


class StockTrackConfirmation(models.TransientModel):
    _inherit = 'stock.track.confirmation'

    inventory_id = fields.Many2one('stock.inventory', 'Inventory', check_company=True)

    def action_confirm(self):
        self.ensure_one()
        if self.inventory_id:
            return self.inventory_id._action_done()
        return super().action_confirm()
