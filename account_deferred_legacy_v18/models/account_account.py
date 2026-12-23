# -*- coding: utf-8 -*-
from odoo import api, fields, models

class AccountAccount(models.Model):
    _inherit = 'account.account'

    # One model for deferrals (v15-like)
    asset_model = fields.Many2one(
        'account.asset',
        domain=lambda self: [('state', '=', 'model')],
        help="Template used to create Deferred Revenue/Expense from journal items.",
        tracking=True,
    )

    # Virtual helper to know what kind of asset a line would create
    asset_type = fields.Selection(
        [('sale', 'Deferred Revenue'), ('expense', 'Deferred Expense'), ('purchase', 'Asset')],
        compute='_compute_asset_type',
        store=False,
    )

    @api.depends('account_type')
    def _compute_asset_type(self):
        at = self.env.ref
        type_fixed = at('account.data_account_type_fixed_assets', raise_if_not_found=False)
        type_non_current_asset = at('account.data_account_type_non_current_assets', raise_if_not_found=False)
        type_current_asset = at('account.data_account_type_current_assets', raise_if_not_found=False)
        type_prepay = at('account.data_account_type_prepayments', raise_if_not_found=False)
        type_curr_liab = at('account.data_account_type_current_liabilities', raise_if_not_found=False)
        type_non_curr_liab = at('account.data_account_type_non_current_liabilities', raise_if_not_found=False)

        for rec in self:
            ut = rec.account_type
            t = False
            if ut and ut in ['asset_fixed', 'asset_non_current']:
                t = 'purchase'
            elif ut and ut in ['liability_current', 'liability_non_current']:
                t = 'sale'
            elif ut and ut in ['asset_current', 'asset_prepayments']:
                t = 'expense'
            # if ut and ut in filter(None, [type_fixed, type_non_current_asset]):
            #     t = 'purchase'
            # elif ut and ut in filter(None, [type_curr_liab, type_non_curr_liab]):
            #     t = 'sale'
            # elif ut and ut in filter(None, [type_current_asset, type_prepay]):
            #     t = 'expense'
            rec.asset_type = t
            # base field that toggles the Create Asset behavior
            rec.can_create_asset = bool(t)

    def get_can_asset_create(self):
        at = self.env.ref
        ut = self.account_type
        t = False
        if ut and ut in ['asset_fixed', 'asset_non_current']:
            t = 'purchase'
        elif ut and ut in ['liability_current', 'liability_non_current']:
            t = 'sale'
        elif ut and ut in ['asset_current', 'asset_prepayments']:
            t = 'expense'
        return bool(t) and self.asset_model
