from odoo import models, fields, api, _


class ProductCategory(models.Model):
    _inherit = "product.category"

    property_internal_stock_account_income_categ_id = fields.Many2one('account.account', string="Income Account (Local)", company_dependent=True,)
    property_external_stock_account_income_categ_id = fields.Many2one('account.account', string="Income Account (Oversea)", company_dependent=True,)
