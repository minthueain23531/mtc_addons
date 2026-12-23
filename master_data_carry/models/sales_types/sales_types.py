from odoo import models, fields, api


class SalesTypes(models.Model):
    _name = 'sales.types'
    _description = 'Sales Types'
    _order = 'name'

    name = fields.Char(string='Name', required=True)

    _sql_constraints = [
        ('name_unique', 'unique(name)', 'Sales Type name must be unique!')
    ]