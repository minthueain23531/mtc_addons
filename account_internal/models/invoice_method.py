from odoo import models,fields,api


class InvoiceMethod(models.Model):
    _name = 'invoice.method'
    _description = 'Invoice Method'

    name = fields.Char(string='Name')