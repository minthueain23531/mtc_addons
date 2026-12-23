from odoo.exceptions import UserError, ValidationError
from odoo import models, fields, api, _
from odoo.addons.report_xlsx_helper.models.report_helper import ReportHelperMixin
from datetime import date


class AccountPayment(models.Model,ReportHelperMixin):
    _inherit = "account.payment"

    payment_request_ids = fields.Many2many('payment.request', 'rel_payment_pr', 'payment_id', 'pr_id', string="Payment Request", domain="[('partner_id', '=', partner_id), ('sub_type', 'in', ['other']), ('state', '=', 'final_approve')]")
    filter_payment_request_ids = fields.Many2many('payment.request', 'rel_payment_pr_filter', 'payment_id', 'pr_id', string="PR Filter")
    #for report
    # cash_amount = fields.Monetary(compute='_compute_payment_type_amounts', store=False, currency_field='currency_id')
    # cheque_amount = fields.Monetary(compute='_compute_payment_type_amounts', store=False, currency_field='currency_id')
    # bank_amount = fields.Monetary(compute='_compute_payment_type_amounts', store=False, currency_field='currency_id')
    # total_amount = fields.Monetary(compute='_compute_payment_type_amounts', store=False, currency_field='currency_id')

    pr_balance = fields.Float(compute="compute_pr_balance", string="Remaining Balance", store=True, copy=False)
    payment_term = fields.Selection(
        [('cash', 'Cash Transfer'), ('bank', 'Bank Transfer'), ('cheque', 'Cheque Transfer')],
        string='Payment Term',
        store=True,readonly=False)
    payment_request_type = fields.Selection(
        selection=[('deposit', 'Deposit'), ('other', 'Direct Payment')],
        compute="_compute_payment_request_type",
        store=True
    )

    def write(self, vals):
        old_requests = self.mapped('payment_request_ids')

        res = super().write(vals)

        new_requests = self.mapped('payment_request_ids')

        (old_requests | new_requests)._compute_payment_state()

        return res

    @api.model_create_multi
    def create(self, vals_list):
        payments = super().create(vals_list)

        payments.mapped('payment_request_ids')._compute_payment_state()

        return payments

    def unlink(self):
        requests = self.mapped('payment_request_ids')

        res = super().unlink()

        requests._compute_payment_state()

        return res

    @api.depends('payment_request_ids.sub_type')
    def _compute_payment_request_type(self):
        for rec in self:
            rec.payment_request_type = rec.payment_request_ids[:1].sub_type

    # @api.depends('payment_request_ids', 'payment_request_ids.actual_payment', 'payment_request_ids.change_amt', 'amount', 'state', 'reconciled_invoice_ids', 'reconciled_bill_ids')
    @api.depends('state','payment_request_ids', 'amount', 'move_id.entry_balance', 'move_id.line_ids.amount_residual', 'contra_move_id', 'contra_move_id.state', 'contra_move_id.line_ids', 'contra_move_id.line_ids.amount_residual')
    def compute_pr_balance(self):
        for rec in self:
            balance = 0.0
            # if rec.payment_request_ids:
            #     balance = rec.payment_request_ids.get_actual_balance()
            balance = rec.get_pr_balance()
            rec.pr_balance = balance

    def get_pr_balance(self):
        if self.state not in ['draft', 'canceled', 'rejected']:
            if self.contra_move_id and self.contra_move_id.state == 'posted':
                # return self.contra_move_id.get_remaining_balance()
                return self.contra_move_id.entry_balance_currency
            elif self.reconciled_invoice_ids or self.reconciled_bill_ids:
                # return self.move_id.get_remaining_balance()
                return self.move_id.entry_balance_currency
            else:
                # return self.move_id.get_remaining_balance()
                return self.move_id.entry_balance_currency
            # elif self.payment_request_ids:
            #     return 0.0
            # else:
            #     return self.amount
        else:
            return self.amount

    # @api.depends('payment_request_ids.request_line.amount', 'payment_request_ids.payment_type')
    # def _compute_payment_type_amounts(self):
    #     for record in self:
    #         cash = cheque = bank = total = 0.0
    #         for req in record.payment_request_ids:
    #             for line in req.request_line:
    #                 total += line.amount
    #                 if req.payment_type == 'cash':
    #                     cash += line.amount
    #                 elif req.payment_type == 'cheque':
    #                     cheque += line.amount
    #                 elif req.payment_type == 'bank':
    #                     bank += line.amount
    #         record.cash_amount = cash
    #         record.cheque_amount = cheque
    #         record.bank_amount = bank
    #         record.total_amount = total
######################################################################
    def check_can_access_to_reconcile_1(self, move_id, sp_id, type):
        result = False
        move_id = move_id.id
        for pr in self.payment_request_ids:
            if not result:
                for line_id in pr.request_line:
                    if type == 'out_invoice':
                        result = not line_id.sale_ids and not line_id.invoice_ids
                        if not result:
                            if move_id:
                                result = move_id in line_id.invoice_ids.ids
                            if sp_id and not result:
                                result = sp_id in line_id.sale_ids.ids
                    elif type in ['in_refund']:
                        result = not line_id.purchase_ids and not line_id.move_ids
                        if not result:
                            if move_id:
                                result = move_id in line_id.move_ids.ids
                            if sp_id and not result:
                                result = sp_id in line_id.purchase_ids.ids
        return result

    @api.onchange('payment_request_ids')
    def onchange_payment_request_ids(self):
        for rec in self:
            amount = 0.0
            if rec.payment_request_ids:
                amount = rec.payment_request_ids.get_actual_balance()
                amount = self.env.company.currency_id._convert(amount, rec.currency_id, self.env.company, rec.date or date.today())
            rec.amount = amount

    # @api.constrains('payment_request_ids', 'amount')
    # def constrains_check_payment_request_amount(self):
    #     for rec in self:
    #         if rec.payment_request_ids:
    #             balance = self.env.company.currency_id._convert(rec.payment_request_ids.get_actual_balance(), rec.currency_id, self.env.company, rec.date or date.today())
    #             if rec.amount > balance:
    #                 raise ValidationError('Payment Amount must not be greater than approved amount.')
