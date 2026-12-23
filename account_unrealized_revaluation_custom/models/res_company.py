from odoo import fields, models


class ResCompany(models.Model):
    _inherit = 'res.company'

    exchange_valuation_asset_account_id = fields.Many2one(
        comodel_name='account.account',
        string='Exchange Valuation Asset Account',
        check_company=True,
        domain=[('account_type', '=', 'asset_current'), ('deprecated', '=', False)],
    )
    exchange_valuation_liability_account_id = fields.Many2one(
        comodel_name='account.account',
        string='Exchange Valuation Liability Account',
        check_company=True,
        domain=[('account_type', '=', 'liability_current'), ('deprecated', '=', False)],
    )
    unrealized_exchange_loss_account_id = fields.Many2one(
        comodel_name='account.account',
        string='Unrealized Exchange Loss Account',
        check_company=True,
        domain=[
            ('account_type', 'in', ('expense', 'expense_depreciation', 'expense_direct_cost')),
            ('deprecated', '=', False),
        ],
    )
    unrealized_exchange_gain_account_id = fields.Many2one(
        comodel_name='account.account',
        string='Unrealized Exchange Gain Account',
        check_company=True,
        domain=[
            ('account_type', 'in', ('income', 'income_other')),
            ('deprecated', '=', False),
        ],
    )
