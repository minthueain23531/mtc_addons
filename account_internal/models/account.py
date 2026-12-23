from odoo import api, fields, models, _, tools


class AccountAccount(models.Model):
    _inherit = 'account.account'

    account_type = fields.Selection(
        selection=[
            ("asset_receivable", "Receivable"),
            ("asset_cash", "Bank and Cash"),
            ("asset_current", "Current Assets"),
            ("asset_non_current", "Non-current Assets"),
            ("asset_prepayments", "Prepayments"),
            ("asset_fixed", "Fixed Assets"),
            ("asset_tangible", "Tangible Assets"),
            ("asset_intangible", "Intangible Assets"),
            ("asset_investment", "Investment"),
            ("liability_payable", "Payable"),
            ("liability_credit_card", "Credit Card"),
            ("liability_current", "Current Liabilities"),
            ("liability_non_current", "Non-current Liabilities"),
            ("equity", "Equity"),
            ("equity_unaffected", "Current Year Earnings"),
            ("income", "Income"),
            ("income_other", "Other Income"),
            ("expense", "Expenses"),
            ("expense_depreciation", "Depreciation"),
            ("expense_direct_cost", "Cost of Revenue"),
            ('expense_administration', "Administration Expenses"),
            ('expense_operating', "Operating Expenses"),
            ('expense_sale_marketing', "Selling & Marketing Expenses"),
            ('expense_administrative', "Administrative Expenses"),
            ('expense_other_operating', "Other Operating Expenses"),
            ('expense_interest', "Interest Expenses"),
            ('expense_finance_cost', "Finance Cost"),
            ('expense_bank_loan_charges', "Bank Loan Charges"),
            ('expense_cost_of_goods_sold', "Cost Of Goods Sold"),
            ("off_balance", "Off-Balance Sheet"),
        ],
        string="Type", tracking=True,
        required=True,
        compute='_compute_account_type', store=True, readonly=False, precompute=True,
        help="Account Type is used for information purpose, to generate country-specific legal reports, and set the rules to close a fiscal year and generate opening entries."
    )

    # def auto_generate_asset(self):
    #     res = super(AccountAccount, self).auto_generate_asset()
    #     res = res or self.account_type in ('asset_current', 'asset_tangible', 'asset_intangible')
    #     return res

    @api.depends('account_type')
    def _compute_include_initial_balance(self):
        for account in self:
            # print ("_compute_include_initial_balance...inehrit..")
            account.include_initial_balance = account.account_type not in ('income', 'income_other',
                                                                           'expense','expense_depreciation',
                                                                           'expense_direct_cost', 'off_balance',
                                                                           'expense_administration', 'expense_operating',
                                                                           'expense_sale_marketing', 'expense_administrative',
                                                                           'expense_other_operating', 'expense_interest',
                                                                           'expense_finance_cost', 'expense_bank_loan_charges',
                                                                           'expense_cost_of_goods_sold'
                                                                           )
