from odoo import models, fields

class StockScrap(models.Model):
    _name = 'stock.scrap'
    _inherit = ['stock.scrap', 'mail.thread', 'mail.activity.mixin']
    _order = 'id desc'



