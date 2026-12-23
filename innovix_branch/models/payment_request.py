from odoo import fields, models


class PaymentRequest(models.Model):
    _inherit = 'payment.request'
    _description = 'Payment Request'

    branch_id = fields.Many2one('res.branch',string='Branch')
