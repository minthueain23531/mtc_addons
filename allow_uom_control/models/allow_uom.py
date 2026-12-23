from odoo import models, fields


class AllowUOM(models.Model):
    _name = "allow.uom"
    _description = "Allow Uom"

    name = fields.Char('Name')

