from odoo import fields, models


class ResCompany(models.Model):
    _inherit = "res.company"

    realized_gain_account_id = fields.Many2one(
        comodel_name="account.account",
        string="Gain Account",
        check_company=True,
        domain="[('deprecated', '=', False)]",
    )
    realized_loss_account_id = fields.Many2one(
        comodel_name="account.account",
        string="Loss Account",
        check_company=True,
        domain="[('deprecated', '=', False)]",
    )
