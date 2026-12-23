from odoo import models, fields, api

class OrderType(models.Model):
    _inherit = 'order.type'
    _description = 'Order Type'

    sale_short_code = fields.Char(string="Sale Short Code", tracking=True)