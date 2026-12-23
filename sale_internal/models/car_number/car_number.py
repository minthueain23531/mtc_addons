from odoo import fields, models, api


class CarNumber(models.Model):
    _name = 'car.number'
    _description = 'Description'

    name = fields.Char(string='Car Number')