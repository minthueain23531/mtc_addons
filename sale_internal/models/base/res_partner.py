from odoo import models, fields, api, _


class ResPartner(models.Model):
    _inherit = "res.partner"

    # These fields are created for vendor and sale order view
    order_type = fields.Many2one('order.type', string="Order Type")
    employee_id = fields.Many2one('hr.employee', string='Sale Person')
