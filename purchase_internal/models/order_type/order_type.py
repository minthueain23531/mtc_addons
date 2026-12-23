from odoo import models, fields, api

class OrderType(models.Model):
    _name = 'order.type'
    _inherit = ['mail.thread']
    _description = 'Order Type'

    name = fields.Char(required=True, tracking=True)
    short_code = fields.Char(required=True, tracking=True)
    use_short_code = fields.Boolean(default=True, tracking=True)

    _sql_constraints = [
        ("order_type_name_unique", "unique(name)", "Name must be unique!"),
        ("order_type_code_unique", "unique(short_code)", "Short code must be unique!"),
    ]