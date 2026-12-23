from odoo import models, fields, api, _


class StockMove(models.Model):
    _inherit = "stock.move"

    inventory_id = fields.Many2one('stock.inventory', 'Inventory', check_company=True)

    def _generate_valuation_lines_data(self, partner_id, qty, debit_value, credit_value, debit_account_id, credit_account_id, svl_id, description):
        result = super()._generate_valuation_lines_data(partner_id, qty, debit_value, credit_value, debit_account_id, credit_account_id, svl_id, description)
        if self and len(self) == 1 and result and self.purchase_line_id:
            if result.get('credit_line_vals'):
                result['credit_line_vals'].update({'analytic_distribution': self.purchase_line_id.analytic_distribution})
            if result.get('debit_line_vals'):
                result['debit_line_vals'].update({'analytic_distribution': self.purchase_line_id.analytic_distribution})
        return result
