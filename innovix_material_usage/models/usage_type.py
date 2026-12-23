from odoo import _, api, fields, models


class UsageType(models.Model):
    _name = 'usage.type'
    _description = 'Usage Type'

    name = fields.Char(string="Type")