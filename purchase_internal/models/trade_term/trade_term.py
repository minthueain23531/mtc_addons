from odoo import models,fields,api


class TradeTerm(models.Model):
    _name = 'trade.term'
    _description = 'Trade Term'

    name = fields.Char('Name')