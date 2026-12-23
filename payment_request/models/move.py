from odoo.exceptions import UserError, ValidationError
from odoo import models, fields, api, _


class MoveEntry(models.Model):
    _inherit = "account.move"

    def check_can_access_to_reconcile(self, match_ids=[], type=''):
        result = False
        if self:
            if self.move_type not in ['entry']:
                return True
            if not match_ids:
                return False
            sp_id = 0
            move_id = match_ids[0].id
            if len(match_ids) > 1:
                sp_id = match_ids[1].id
            payment_id = self.env['account.payment'].search([('contra_move_id', '=', self.id)], limit=1)
            if payment_id:
                payment_id = payment_id[0]
                line_id = self.env['payment.request.line'].search([('payment_ids', 'in', payment_id.id), ('request_id.state', '=', 'final_approve'), ('request_id.partner_id', '=', self.partner_id.id)], limit=1)
                if line_id:
                    if type == 'out_invoice':
                        result = not line_id.sale_ids and not line_id.invoice_ids
                        if not result:
                            if move_id:
                                result = move_id in line_id.invoice_ids.ids
                            if sp_id and not result:
                                result = sp_id in line_id.sale_ids.ids
                    elif type in ['in_invoice']:
                        result = not line_id.purchase_ids and not line_id.move_ids
                        if not result:
                            if move_id:
                                result = move_id in line_id.move_ids.ids
                            if sp_id and not result:
                                result = sp_id in line_id.purchase_ids.ids
        return result

    # def check_can_access_to_reconcile(self, match_ids=[], type=''):
    #     result = False
    #     if self:
    #         if self.move_type not in ['entry']:
    #             return True
    #         if not match_ids:
    #             return False
    #         sp_id = 0
    #         move_id = match_ids[0].id
    #         if len(match_ids) > 1:
    #             sp_id = match_ids[1].id
    #         print ("match_ids...", match_ids)
    #         result = False
    #         if type == 'in_invoice':
    #             if not sp_id:
    #                 # sp_id = self.env['purchase.order']
    #                 sp_id = False
    #             result = True if self.env['payment.request.line'].search([('request_id.state', '=', 'final_approve'), ('request_id.partner_id', '=', self.partner_id.id), '|', ('move_ids', 'in', move_id), ('purchase_ids', 'in', sp_id)]) else False
    #         elif type in ['out_invoice']:
    #             if not sp_id:
    #                 # sp_id = self.env['sale.order']
    #                 sp_id = False
    #             result = True if self.env['payment.request.line'].search([('request_id.state', '=', 'final_approve'), ('request_id.partner_id', '=', self.partner_id.id), '|', ('invoice_ids', 'in', move_id), ('purchase_ids', 'in', sp_id)]) else False
    #         print ('sp check=>', result)
    #     return result

    def _compute_payments_widget_to_reconcile_info(self):
        for move in self:
            move.invoice_outstanding_credits_debits_widget = False
            move.invoice_has_outstanding = False

            if move.state != 'posted' \
                    or move.payment_state not in ('not_paid', 'partial') \
                    or not move.is_invoice(include_receipts=True):
                continue

            pay_term_lines = move.line_ids\
                .filtered(lambda line: line.account_id.account_type in ('asset_receivable', 'liability_payable'))

            domain = [
                ('account_id', 'in', pay_term_lines.account_id.ids),
                ('parent_state', '=', 'posted'),
                ('partner_id', '=', move.commercial_partner_id.id),
                ('reconciled', '=', False),
                '|', ('amount_residual', '!=', 0.0), ('amount_residual_currency', '!=', 0.0),
            ]

            payments_widget_vals = {'outstanding': True, 'content': [], 'move_id': move.id}

            if move.is_inbound():
                domain.append(('balance', '<', 0.0))
                payments_widget_vals['title'] = _('Outstanding credits')
            else:
                domain.append(('balance', '>', 0.0))
                payments_widget_vals['title'] = _('Outstanding debits')

            for line in self.env['account.move.line'].search(domain):

                if line.currency_id == move.currency_id:
                    # Same foreign currency.
                    amount = abs(line.amount_residual_currency)
                else:
                    # Different foreign currencies.
                    amount = line.company_currency_id._convert(
                        abs(line.amount_residual),
                        move.currency_id,
                        move.company_id,
                        line.date,
                    )

                if move.currency_id.is_zero(amount):
                    continue

                # Condition Bill For Payment Reqeust Decision
                can_access = True
                # Condition Bill For Payment Reqeust Decision
                if self.move_type in ['in_invoice']:
                    match_ids = [self]
                    purchase_id = self.line_ids.purchase_line_id.order_id
                    if purchase_id:
                        match_ids.append(purchase_id[0])
                    can_access = line.payment_id.check_can_access_to_reconcile_1(self, purchase_id, 'in_invoice')
                    if not can_access:
                        can_access = line.move_id.check_can_access_to_reconcile(match_ids, 'in_invoice')

                # Condition Invoice For Payment Reqeust Decision
                if self.move_type in ['out_refund']:
                    match_ids = [self]
                    sale_id = self.line_ids.sale_line_ids.order_id
                    if sale_id:
                        match_ids.append(sale_id[0])
                    can_access = line.payment_id.check_can_access_to_reconcile_1(self, sale_id, 'out_refund')
                    if not can_access:
                        can_access = line.move_id.check_can_access_to_reconcile(match_ids, 'out_refund')
                # can_access = True
                if can_access:
                    payments_widget_vals['content'].append({
                        'journal_name': line.ref or line.move_id.name,
                        'amount': amount,
                        'currency_id': move.currency_id.id,
                        'id': line.id,
                        'move_id': line.move_id.id,
                        'date': fields.Date.to_string(line.date),
                        'account_payment_id': line.payment_id.id,
                    })

            if not payments_widget_vals['content']:
                continue

            move.invoice_outstanding_credits_debits_widget = payments_widget_vals
            move.invoice_has_outstanding = True


class MoveLine(models.Model):
    _inherit = "account.move.line"

    def remove_move_reconcile(self):
        """ Undo a reconciliation """
        for i in self.matched_credit_ids:
            if i.debit_move_id.payment_id.payment_request_ids:
                i.debit_move_id.payment_id.payment_request_ids = None
            if i.credit_move_id.payment_id.payment_request_ids:
                i.credit_move_id.payment_id.payment_request_ids = None
        res = super(MoveLine, self).remove_move_reconcile()
        return res
