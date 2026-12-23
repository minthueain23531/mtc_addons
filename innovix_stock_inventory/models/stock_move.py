from odoo import models, fields, api, _


class StockMove(models.Model):
    _inherit = "stock.move"

    inventory_id = fields.Many2one('stock.inventory', 'Inventory', check_company=True)

    def _generate_valuation_lines_data(self, partner_id, qty, debit_value, credit_value, debit_account_id, credit_account_id, svl_id, description):

        # Define Stock input & output account if stock adjustment transfer
        if not self.picking_id and self.product_id and self.inventory_id:
            if self.product_id.categ_id.property_stock_account_current_liability_categ_id and qty > 0:
                credit_account_id = self.product_id.categ_id.property_stock_account_current_liability_categ_id.id
            if self.product_id.categ_id.property_stock_account_current_asset_categ_id and qty < 0:
                debit_account_id = self.product_id.categ_id.property_stock_account_current_asset_categ_id.id
            # if self.product_id.categ_id.property_account_income_categ_id:
            #     credit_account_id = self.product_id.categ_id.property_account_income_categ_id.id
            # if self.product_id.categ_id.property_account_expense_categ_id:
            #     debit_account_id = self.product_id.categ_id.property_account_expense_categ_id.id

        rslt = super()._generate_valuation_lines_data(partner_id, qty, debit_value, credit_value, debit_account_id, credit_account_id, svl_id, description)
        return rslt
