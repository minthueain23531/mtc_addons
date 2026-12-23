from odoo import api, fields, models, _
from odoo.osv import expression
from odoo.exceptions import UserError, ValidationError
import copy


class AccountPayment(models.Model):
    _inherit = 'account.payment'

    contra_move_id = fields.Many2one('account.move', string="Contra Move", copy=False)
    refund_origin_payment_id = fields.Many2one('account.payment', string='Refund Payment', copy=False)
    generate_refund_payment_id = fields.Many2one('account.payment', string="Generate refund Payment", copy=False)

    def get_entry_balance(self):
        if self.contra_move_id:
            self.contra_move_id._compute_entry_balance()
            return self.contra_move_id.entry_balance_currency or self.contra_move_id.entry_balance
        return self.entry_balance_currency or self.entry_balance

    def action_draft(self):
        if self.refund_origin_payment_id or self.generate_refund_payment_id:
            raise ValidationError('Refund Payment Can not Reset To Draft')
        return super().action_draft()

    def action_contra_refund(self):
        if self.contra_move_id.state not in ['draft'] and self.move_id.state not in ['posted']:
            raise ValidationError('Contra and Payment is not in Valid State.')
        ref_payment_id = self.copy()
        ref_payment_id.payment_type = 'outbound'
        val = {
            'payment_type': 'outbound',
            'refund_origin_payment_id': self.id,
        }
        if self._context.get('date'):
            val.update({'date': self._context['date']})
        ref_payment_id.write(val)
        if not ref_payment_id:
            raise ValidationError('Refund Create Fail.')
        self.generate_refund_payment_id = ref_payment_id
        return ref_payment_id

    def action_post(self):
        if self.refund_origin_payment_id:
            if self.refund_origin_payment_id.contra_move_id.state != 'draft':
                raise ValidationError('Your Contra not in Valid State.')
            self.refund_origin_payment_id.contra_move_id.button_cancel()

        res = super().action_post()
        if self.refund_origin_payment_id:
            self.message_post(
                body=_(f"Successfully Refund this Payment {self.refund_origin_payment_id.name}"),
                message_type='comment'
            )
            self.refund_origin_payment_id.message_post(
                body=_(f"Contra Cancelled From {self.name}"),
                message_type='comment'
            )
        return res


    def action_create_contra(self):
        for rec in self:
            rec.action_draft()
            amt_cpy = rec.amount
            rec.amount = 1
            rec.action_post()
            rec.action_draft()
            rec.amount = amt_cpy
            rec.action_post()
            rec.contra_move_id.action_post()

    def create_contra_reconcile_entry(self, res):
        copy_res = copy.deepcopy(res)
        debit_acc_id = credit_acc_id = None
        if not self.partner_id.property_account_current_liabilities_id or not self.partner_id.property_account_current_asset_id:
            raise ValidationError('Please Define Current Asset or Liabilities Account on Partner.')
        if not self.company_id.contra_journal_id:
            raise ValidationError("Please Define Contra Journal")
        # if self.payment_type in ['inbound']:
        #     debit_acc_id = self.partner_id.property_account_current_liabilities_id
        #     credit_acc_id = self.partner_id.property_account_receivable_id
        # if self.payment_type in ['outbound']:
        #     credit_acc_id = self.partner_id.property_account_current_asset_id
        #     debit_acc_id = self.partner_id.property_account_payable_id

        if self.partner_type == 'supplier':
            if self.payment_type in ['outbound']:
                credit_acc_id = self.partner_id.property_account_current_asset_id
                debit_acc_id = self.partner_id.property_account_payable_id
            else:
                credit_acc_id = self.partner_id.property_account_payable_id
                debit_acc_id = self.partner_id.property_account_current_asset_id
        if self.partner_type == 'customer':
            if self.payment_type in ['inbound']:
                debit_acc_id = self.partner_id.property_account_current_liabilities_id
                credit_acc_id = self.partner_id.property_account_receivable_id
            else:
                debit_acc_id = self.partner_id.property_account_receivable_id
                credit_acc_id = self.partner_id.property_account_current_liabilities_id

        if debit_acc_id and credit_acc_id and self.company_id.contra_journal_id:
            if not self.payment_method_line_id.payment_account_id:
                raise ValidationError("Please Define Payment Account on Journal")
            for i in copy_res:
                if i['amount_currency'] > 0.0:
                    i['account_id'] = debit_acc_id.id
                else:
                    i['account_id'] = credit_acc_id.id

            if not self.contra_move_id:
                move_val = {
                    'journal_id': self.company_id.contra_journal_id.id,
                    'move_type': 'entry',
                    'company_id': self.company_id.id,
                    'partner_id': self.partner_id.id,
                    'date': self.date,
                    'ref': self.name,
                    'res_branch_id': self.res_branch_id.id,
                }
                move_id = self.env['account.move'].create(move_val)
                for i in copy_res:
                    i.update({
                        'move_id': move_id.id,
                        'analytic_distribution': self.analytic_distribution
                    })
                move_id.line_ids.create(copy_res)
                self.contra_move_id = move_id.id
            else:
                for i in copy_res:
                    i.update({
                        'move_id': self.contra_move_id.id,
                    })
                self.contra_move_id.line_ids.unlink()
                self.contra_move_id.line_ids.create(copy_res)

    @api.depends('journal_id', 'partner_id', 'partner_type', 'contra_move_id', 'amount')
    def _compute_destination_account_id(self):
        res = super(AccountPayment, self)._compute_destination_account_id()
        self.destination_account_id = False
        for pay in self:
            # if pay.is_internal_transfer:
            #     pay.destination_account_id = pay.destination_journal_id.company_id.transfer_account_id
            if pay.partner_type == 'customer':
                # Receive money from invoice or send money to refund it.
                if pay.partner_id:
                    if pay.partner_id.with_company(pay.company_id).property_account_current_liabilities_id:
                        pay.destination_account_id = pay.partner_id.with_company(pay.company_id).property_account_current_liabilities_id
                    else:
                        pay.destination_account_id = pay.partner_id.with_company(pay.company_id).property_account_receivable_id
                else:
                    pay.destination_account_id = self.env['account.account'].with_company(pay.company_id).search([
                        *self.env['account.account']._check_company_domain(pay.company_id),
                        ('account_type', '=', 'asset_receivable'),
                        ('deprecated', '=', False),
                    ], limit=1)
            elif pay.partner_type == 'supplier':
                # Send money to pay a bill or receive money to refund it.
                if pay.partner_id:
                    if pay.partner_id.with_company(pay.company_id).property_account_current_asset_id:
                        pay.destination_account_id = pay.partner_id.with_company(pay.company_id).property_account_current_asset_id
                    else:
                        pay.destination_account_id = pay.partner_id.with_company(pay.company_id).property_account_payable_id
                else:
                    pay.destination_account_id = self.env['account.account'].with_company(pay.company_id).search([
                        *self.env['account.account']._check_company_domain(pay.company_id),
                        ('account_type', '=', 'liability_payable'),
                        ('deprecated', '=', False),
                    ], limit=1)
        return res

    # def _prepare_move_line_default_vals(self, write_off_line_vals=None):
    #     res = super(AccountPayment, self)._prepare_move_line_default_vals(write_off_line_vals=write_off_line_vals)
    #     self.create_contra_reconcile_entry(res)
    #     return res

    def _prepare_move_line_default_vals(self, write_off_line_vals=None, force_balance=None):
        res = super(AccountPayment, self)._prepare_move_line_default_vals(write_off_line_vals=write_off_line_vals, force_balance=force_balance)
        if not self._context.get('dont_redirect_to_payments') and not self._context.get('hr_return_advance') and not self.refund_origin_payment_id:
            self.create_contra_reconcile_entry(res)
        return res

    def _synchronize_from_moves(self, changed_fields):
        ''' Update the account.payment regarding its related account.move.
        Also, check both models are still consistent.
        :param changed_fields: A set containing all modified fields on account.move.
        '''
        if self._context.get('skip_account_move_synchronization'):
            return

        for pay in self.with_context(skip_account_move_synchronization=True):

            # After the migration to 14.0, the journal entry could be shared between the account.payment and the
            # account.bank.statement.line. In that case, the synchronization will only be made with the statement line.
            if pay.move_id.statement_line_id:
                continue

            move = pay.move_id
            move_vals_to_write = {}
            payment_vals_to_write = {}

            if 'journal_id' in changed_fields:
                if pay.journal_id.type not in ('bank', 'cash'):
                    raise UserError(_("A payment must always belongs to a bank or cash journal."))

            if 'line_ids' in changed_fields:
                all_lines = move.line_ids
                liquidity_lines, counterpart_lines, writeoff_lines = pay._seek_for_lines()

                if len(liquidity_lines) != 1:
                    raise UserError(_(
                        "Journal Entry %s is not valid. In order to proceed, the journal items must "
                        "include one and only one outstanding payments/receipts account.",
                        move.display_name,
                    ))

                # if len(counterpart_lines) != 1:
                #     raise UserError(_(
                #         "Journal Entry %s is not valid. In order to proceed, the journal items must "
                #         "include one and only one receivable/payable acc>>>ount (with an exception of "
                #         "internal transfers).",
                #         move.display_name,
                #     ))

                if any(line.currency_id != all_lines[0].currency_id for line in all_lines):
                    raise UserError(_(
                        "Journal Entry %s is not valid. In order to proceed, the journal items must "
                        "share the same currency.",
                        move.display_name,
                    ))

                if any(line.partner_id != all_lines[0].partner_id for line in all_lines):
                    raise UserError(_(
                        "Journal Entry %s is not valid. In order to proceed, the journal items must "
                        "share the same partner.",
                        move.display_name,
                    ))

                if counterpart_lines.account_id.account_type == 'asset_receivable':
                    partner_type = 'customer'
                else:
                    partner_type = 'supplier'

                liquidity_amount = liquidity_lines.amount_currency

                move_vals_to_write.update({
                    'currency_id': liquidity_lines.currency_id.id,
                    'partner_id': liquidity_lines.partner_id.id,
                })
                payment_vals_to_write.update({
                    'amount': abs(liquidity_amount),
                    'partner_type': partner_type,
                    'currency_id': liquidity_lines.currency_id.id,
                    'destination_account_id': counterpart_lines.account_id.id,
                    'partner_id': liquidity_lines.partner_id.id,
                })
                if liquidity_amount > 0.0:
                    payment_vals_to_write.update({'payment_type': 'inbound'})
                elif liquidity_amount < 0.0:
                    payment_vals_to_write.update({'payment_type': 'outbound'})

            move.write(move._cleanup_write_orm_values(move, move_vals_to_write))
            pay.write(move._cleanup_write_orm_values(pay, payment_vals_to_write))
