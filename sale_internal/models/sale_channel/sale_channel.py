from odoo import fields, models, api


class SaleChannel(models.Model):
    _name = 'sale.channel'
    _description = 'Sale Channel'

    name = fields.Char('Name', required=True)
    pricelist_id = fields.Many2one('product.pricelist', 'Price List', required=True)
