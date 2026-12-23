from odoo import models, fields


class CustomUOM(models.Model):
    _name = "custom.uom"
    _description = "Custom Uom"

    name = fields.Char('Name')
