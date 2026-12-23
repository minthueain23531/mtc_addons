from odoo import models, fields, api, _
from datetime import date, datetime,timedelta

class StockMove(models.Model):
    _inherit = "stock.move"

    res_branch_id = fields.Many2one('res.branch',string='Branch',related='picking_id.res_branch_id')

    def _create_account_move_line(self, **kwargs):
        res = super()._create_account_move_line(**kwargs)
        if self.res_branch_id:
            res.write({'res_branch_id': self.res_branch_id.id})
        return res

    def _create_svl(self, quantity, cost, credit_account_id=False, debit_account_id=False, journal_id=False):
        svl = super()._create_svl(quantity, cost, credit_account_id, debit_account_id, journal_id)
        if self.res_branch_id and svl:
            svl.write({'res_branch_id': self.res_branch_id.id})
        return svl

    def _prepare_account_move_vals(self, credit_account_id, debit_account_id, journal_id, qty, description, svl_id, cost):
        result = super()._prepare_account_move_vals(credit_account_id=credit_account_id, debit_account_id=debit_account_id, journal_id=journal_id, qty=qty, description=description, svl_id=svl_id, cost=cost)
        if self and len(self) == 1 and result and self.purchase_line_id:
            result.update({'res_branch_id': self.purchase_line_id.order_id.branch_id.id})
        return result
