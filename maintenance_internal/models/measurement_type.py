from odoo import models, fields, api


class MeasurementType(models.Model):
    _name = 'measurement.type'
    _description = 'Measurement Type'

    name = fields.Char(string='Name', required=True)