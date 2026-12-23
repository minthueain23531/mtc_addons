from odoo import models, fields, api, _


class CategoryAccountConfig(models.Model):
    _name = "product.category.account.config"
    _description = "Product Category Account Config"

    account_id = fields.Many2one('account.account', string="Income Account", company_dependent=True,)
    partner_type_id = fields.Many2one('res.partner.type', string='Partner Type')
    category_id = fields.Many2one('product.category', string="Category")


class ProductCategory(models.Model):
    _inherit = "product.category"

    account_config_line = fields.One2many('product.category.account.config', 'category_id', string="Account Config Line")
