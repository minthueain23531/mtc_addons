from odoo import models, fields, api, _
from odoo.exceptions import UserError
from datetime import date


class PaymentRequestLineWizard(models.TransientModel):
    _name = 'payment.request.line.wizard'
    _description = "Payment Request Line Wizard"

    payment_request_line_id = fields.Many2one('payment.request.line', string='Payment Request Line')
    amount = fields.Float(string='Amount', related='payment_request_line_id.amount', store=True)
    generated_amount = fields.Float(string='Generated Amount', related='payment_request_line_id.generated_amount', store=True)
    balance = fields.Float(string='Balance', related='payment_request_line_id.balance', store=True)
    refund_balance = fields.Float(string='Balance', store=True)
    amount_to_generate = fields.Float(string='Amount to Generate')
    journal_id = fields.Many2one('account.journal', string="Journal", domain="[('type', 'in', ['cash', 'bank'])]", )
    date = fields.Date('Payment Date')
    exchange_rate = fields.Float(compute='_compute_exchange_rate', string='Exchange Rate', store=True, precompute=True, readonly=False, copy=False,
                                 digits=0, help="Currency rate from company currency to document currency.",)
    payment_term = fields.Selection(
        [('cash', 'Cash Transfer'), ('bank', 'Bank Transfer'), ('cheque', 'Cheque Transfer')],
        string='Payment Term',
        compute='_compute_payment_term',store=True,readonly=False)
    refund = fields.Boolean('Refund')

    @api.onchange('payment_request_line_id')
    def onchange_payment_request_line_id(self):
        amount = 0.0
        if self.payment_request_line_id:
            if self.payment_request_line_id.request_id.type == 'customer' and self.payment_request_line_id.request_id.sub_type == 'deposit':
                amount = sum(i.get_entry_balance() for i in self.payment_request_line_id.payment_ids) * -1
                self.refund = True
                self.amount_to_generate = amount
        self.refund_balance = amount

    @api.depends('payment_request_line_id', 'payment_request_line_id.request_id.payment_type')
    def _compute_payment_term(self):
        for rec in self:
            rec.payment_term = (
                rec.payment_request_line_id.request_id.payment_type
                if rec.payment_request_line_id and rec.payment_request_line_id.request_id
                else False
            )

    @api.depends('payment_request_line_id.currency_id', 'date')
    def _compute_exchange_rate(self):
        for rec in self:
            if self.env.company.currency_id == rec.payment_request_line_id.currency_id:
                rec.exchange_rate = 1
            else:
                rec.exchange_rate = rec.payment_request_line_id.currency_id._convert(1, self.env.company.currency_id, rec.payment_request_line_id.request_id.company_id,
                                                              rec.date or date.today())


    def action_generate_payment(self):
        if self.refund:
            if self.amount_to_generate  > self.refund_balance or self.amount_to_generate > self.balance:
                raise UserError(_('Amount to generate cannot be greater than balance'))
        else:
            if self.amount_to_generate  > self.balance:
                raise UserError(_('Amount to generate cannot be greater than balance'))
        if self.amount_to_generate == 0:
            raise UserError(_('Amount to generate cannot be 0'))
        self.payment_request_line_id.create_payment(self.amount_to_generate,self.journal_id,self.payment_term,self.date, exchange_rate=self.exchange_rate)
