from odoo import models,fields,api

class ShippingDocumentInternal(models.Model):
    _inherit = 'shipping.document'

    car_number_id = fields.Many2one('car.number',string='Car Number')
    floor_number = fields.Char(string='Floor Number')


