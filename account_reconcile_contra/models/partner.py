from odoo import api, fields, models, _


class ResPartner(models.Model):
    _inherit = 'res.partner'

    property_account_payable_id = fields.Many2one('account.account', company_dependent=True,
                                                  string="Account Payable",
                                                  domain="[('deprecated', '=', False)]",
                                                  help="This account will be used instead of the default one as the payable account for the current partner",
                                                 )
    property_account_receivable_id = fields.Many2one('account.account', company_dependent=True,
                                                     string="Account Receivable",
                                                     domain="[('deprecated', '=', False)]",
                                                     help="This account will be used instead of the default one as the receivable account for the current partner",
                                                     )
    property_account_current_asset_id = fields.Many2one('account.account',
                                                        domain="[('account_type', '=', 'asset_current')]",
                                                        string="Current Asset", company_dependent=True, )
    property_account_current_liabilities_id = fields.Many2one('account.account',
                                                              domain="[('account_type', '=', 'liability_current')]",
                                                              string="Current Liabilities", company_dependent=True, )
    is_coa_installed = fields.Boolean(default=True)
    is_vendor = fields.Boolean(
        string="Is Vendor",
        compute="_compute_is_vendor",
        store=True
    )
    property_account_cogs_account_id = fields.Many2one('account.account', string="COGS Account",
                                                       company_dependent=True, )
    property_account_income_account_id = fields.Many2one('account.account', string="Income Account",
                                                         company_dependent=True, )

    @api.depends('supplier_rank')
    def _compute_is_vendor(self):
        for rec in self:
            rec.is_vendor = rec.supplier_rank > 0
