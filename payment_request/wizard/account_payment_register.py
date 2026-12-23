from odoo import models, fields, api, _
from odoo.exceptions import ValidationError
from datetime import date


class AccountPaymentRegister(models.TransientModel):
    _inherit = "account.payment.register"

    payment_request_ids = fields.Many2many('payment.request', 'rel_wizard_pr', 'wizard_id', 'pr_id', string="Payment Request", domain="[('id', 'in', filter_payment_request_ids), ('partner_id', '=', partner_id), ('sub_type', 'in', ['other']), ('state', '=', 'final_approve')]")
    filter_payment_request_ids = fields.Many2many('payment.request', 'rel_wizard_pr_filter', 'wizard_id', 'pr_id', string="PR Filter")
    show_payment_request = fields.Boolean(default=False)

    @api.model
    def default_get(self, fields_list):
        res = super().default_get(fields_list)
        move_id = None
        if self._context.get('active_model') == 'account.move':
            move_id = self.env['account.move'].browse(self._context.get('active_ids', []))
        elif self._context.get('active_model') == 'account.move.line':
            move_id = self.env['account.move.line'].browse(self._context.get('active_ids', [])).move_id
        if move_id:
            sheet_id = self.env['hr.expense.sheet'].search([('account_move_ids', 'in', move_id[0].id)])
            if not sheet_id:
                res['show_payment_request'] = True
        if move_id:
            move_type = move_id.move_type
            sp_id = None
            line_ids = self.env['payment.request.line']
            if move_type not in ['entry']:
                purchase_id = move_id.line_ids.purchase_line_id.order_id
                sale_id = move_id.line_ids.sale_line_ids.order_id
                if purchase_id:
                    sp_id = purchase_id[0]
                if sale_id:
                    sp_id = sale_id[0]
                if move_id or sp_id:
                    if move_type in ['in_invoice']:
                        if not sp_id:
                            sp_id = self.env['purchase.order']
                        line_ids += self.env['payment.request.line'].search([('request_id.partner_id', '=', move_id.partner_id.id), ('move_ids', '=', False), ('purchase_ids', '=', False), ('request_id.type', '=', 'supplier'), ('request_id.sub_type', '=', 'other')])

                        if move_id:
                            line_ids += self.env['payment.request.line'].search(
                                [('request_id.partner_id', '=', move_id.partner_id.id), ('move_ids', 'in', move_id.id), ('request_id.type', '=', 'supplier'), ('request_id.sub_type', '=', 'other')])
                        if sp_id:
                            line_ids += self.env['payment.request.line'].search(
                                [('request_id.partner_id', '=', move_id.partner_id.id), ('purchase_ids', 'in', sp_id.id), ('request_id.type', '=', 'supplier'), ('request_id.sub_type', '=', 'other')])
                    elif move_type in ['out_refund']:
                        if not sp_id:
                            sp_id = self.env['sale.order']
                        line_ids += self.env['payment.request.line'].search([('request_id.partner_id', '=', move_id.partner_id.id), ('invoice_ids', '=', False), ('sale_ids', '=', False), ('request_id.type', '=', 'customer'), ('request_id.sub_type', '=', 'other')])

                        if move_id:
                            line_ids += self.env['payment.request.line'].search(
                                [('request_id.partner_id', '=', move_id.partner_id.id), ('invoice_ids', 'in', move_id.id), ('request_id.type', '=', 'customer'), ('request_id.sub_type', '=', 'other')])
                        if sp_id:
                            line_ids += self.env['payment.request.line'].search(
                                [('request_id.partner_id', '=', move_id.partner_id.id), ('sale_ids', 'in', sp_id.id), ('request_id.type', '=', 'customer'), ('request_id.sub_type', '=', 'other')])

                line_ids = line_ids.filtered(lambda x: x.request_id.get_actual_balance() > 0.0)
                if line_ids:
                    res['filter_payment_request_ids'] = [(6, 0, line_ids.request_id.ids)]
        return res

    def _create_payment_vals_from_wizard(self, batch_result=None):
        res = super()._create_payment_vals_from_wizard(batch_result=batch_result)
        res.update({
            'payment_request_ids': [(6, 0, self.payment_request_ids.ids)],
        })
        return res

    @api.onchange('payment_request_ids')
    def onchange_payment_request_ids(self):
        for rec in self:
            amount = 0.0
            if rec.payment_request_ids:
                amount = rec.payment_request_ids.get_actual_balance()
                amount = self.env.company.currency_id._convert(amount, rec.currency_id, self.env.company, rec.payment_date or date.today())
            if amount > 0.0:
                rec.amount = amount
    @api.constrains('payment_request_ids', 'amount')
    def constrains_check_payment_request_amount(self):
        for rec in self:
            if rec.payment_request_ids:
                balance = self.env.company.currency_id._convert(rec.payment_request_ids.get_actual_balance(), rec.currency_id, self.env.company, rec.payment_date or date.today())
                if rec.amount > balance:
                    raise ValidationError('Payment Amount must not be greater than approved amount.')
