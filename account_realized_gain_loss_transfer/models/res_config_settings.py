from odoo import fields, models


class ResConfigSettings(models.TransientModel):
    _inherit = "res.config.settings"

    realized_gain_account_id = fields.Many2one(
        comodel_name="account.account",
        related="company_id.realized_gain_account_id",
        string="Gain Account",
        readonly=False,
        check_company=True,
        domain="[('deprecated', '=', False)]",
    )
    realized_loss_account_id = fields.Many2one(
        comodel_name="account.account",
        related="company_id.realized_loss_account_id",
        string="Loss Account",
        readonly=False,
        check_company=True,
        domain="[('deprecated', '=', False)]",
    )
