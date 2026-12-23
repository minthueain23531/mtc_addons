from odoo import models, fields, api
from odoo.exceptions import ValidationError


class ApprovalPayment(models.Model):
    _name = "approval.matrix"
    _inherit = ['mail.thread']
    _description = 'Approval Matrix'
    _rec_name = 'user_id'

    model_name = fields.Char('Model Name', default='payment.request')
    level = fields.Selection([('1', '1'),
                              ('2', '2'),],
                             string='Level', default='1')
    user_id = fields.Many2one('res.users', string="Approver", tracking=True)
    user_ids = fields.Many2many('res.users', string="Approver", required=True, tracking=True)
    min_amt = fields.Float('Min.', tracking=True)
    max_amt = fields.Float('Max.', tracking=True)
    remark = fields.Char('Remark')
    currency_id = fields.Many2one('res.currency', string="Currency", default=lambda self: self.env.company.currency_id)
    active = fields.Boolean('Active', default=True)

    @api.constrains('min_amt', 'max_amt')
    def constrains_amount(self):
        if self.max_amt > 0.0 and self.min_amt > self.max_amt:
            raise ValidationError('Min Amount must be less then Max Amount.')


class PaymentRequestType(models.Model):
    _name = "payment.request.type"
    _description = "Payment Request Type"

    name = fields.Char("Name", required=True)
