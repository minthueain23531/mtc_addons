from odoo import fields, models, api, _


class ProductCategory(models.Model):
    _inherit = "product.category"

    property_cogs_shortage_account_categ_id = fields.Many2one(
        "account.account",
        string="COGS Shortage Account",
        company_dependent=True,
        check_company=True,
        domain="[('deprecated', '=', False)]",
        help="Account used for the COGS share of purchase stock revaluation.",
    )

    @api.onchange('parent_id')
    def onchange_parent_id(self):
        for rec in self:
            if rec.parent_id:
                rec.property_cogs_shortage_account_categ_id = rec.parent_id.property_cogs_shortage_account_categ_id
        return super().onchange_parent_id()

