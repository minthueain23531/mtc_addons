from odoo import models, fields, api, _


class StockMove(models.Model):
    _inherit = "stock.move"

    inventory_id = fields.Many2one('stock.inventory', 'Inventory', check_company=True)

    def _generate_valuation_lines_data(self, partner_id, qty, debit_value, credit_value, debit_account_id, credit_account_id, svl_id, description):

        # Define Partner COGS Acc if Delivery
        if self.picking_id and self.picking_id.picking_type_id.code == 'outgoing' and self.product_id and self.picking_id.partner_id.property_account_cogs_account_id:
            debit_account_id = self.picking_id.partner_id.property_account_cogs_account_id.id

        rslt = super()._generate_valuation_lines_data(partner_id, qty, debit_value, credit_value, debit_account_id, credit_account_id, svl_id, description)
        return rslt
