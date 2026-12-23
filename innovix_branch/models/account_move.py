from odoo import models, fields, api, _
from datetime import date, datetime, timedelta
from odoo.tools import frozendict


class AccountMove(models.Model):
    _inherit = "account.move"

    res_branch_id = fields.Many2one('res.branch', string='Branch')

    def action_register_payment(self):
        action = super().action_register_payment()
        if self.res_branch_id:
            ctx = dict(action.get('context', {}))
            ctx.update({'default_res_branch_id': self.res_branch_id.id})
            action['context'] = ctx
        return action


class AccountMoveLine(models.Model):
    _inherit = "account.move.line"

    res_branch_id = fields.Many2one('res.branch', string='Branch', related='move_id.res_branch_id', store=True)

    @api.depends('account_id', 'partner_id', 'product_id', 'res_branch_id')
    def _compute_analytic_distribution(self):
        super()._compute_analytic_distribution()
        for line in self:
            if (
                    not line.analytic_distribution
                    and line.res_branch_id
                    and line.res_branch_id.analytic_distribution
            ):
                line.analytic_distribution = dict(
                    line.res_branch_id.analytic_distribution
                )
