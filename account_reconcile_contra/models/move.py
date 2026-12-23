from odoo import api, fields, models, _
from odoo.osv import expression
from odoo.exceptions import UserError, ValidationError
import copy


class AccountMove(models.Model):
    _inherit = 'account.move'

    contra_date = fields.Date(string="Contra Date", default=fields.Date.context_today)
    is_contra_journal = fields.Boolean(string="Is Contra Journal", default=False, compute='_compute_is_contra_journal',
                                       store=True)
    display_amount = fields.Float(compute='compute_display_amt', string="Display Amount", store=True)
    display_payment_id = fields.Many2one('account.payment', string="Ref Payment", compute='compute_display_payment')
    display_currency_id = fields.Many2one('res.currency', string="Currency", compute='compute_display_currency_id')
    entry_balance = fields.Monetary(
        string='Balance',
        compute='_compute_entry_balance', store=True,
    )
    entry_balance_currency = fields.Monetary(
        string='Balance (Currency)',
        compute='_compute_entry_balance', store=True,
    )

    def set_entry_balance(self, move_id, ar_ap=False):
        if move_id:
            if ar_ap:
                self.entry_balance = sum(move_id.line_ids.filtered(lambda x: x.amount_residual != 0.0 and x.account_id.reconcile and x.account_id.account_type in ['asset_receivable', 'liability_payable']).mapped('amount_residual'))
                self.entry_balance_currency = sum(move_id.line_ids.filtered(
                        lambda x: x.amount_residual_currency != 0.0 and x.account_id.reconcile and x.account_id.account_type in ['asset_receivable', 'liability_payable']).mapped(
                        'amount_residual_currency'))
            else:
                self.entry_balance = sum(
                    move_id.line_ids.filtered(lambda x: x.amount_residual != 0.0 and x.account_id.reconcile).mapped(
                        'amount_residual'))
                self.entry_balance_currency = sum(move_id.line_ids.filtered(
                    lambda x: x.amount_residual_currency != 0.0 and x.account_id.reconcile).mapped(
                    'amount_residual_currency'))

    @api.depends('line_ids.amount_residual', 'line_ids.amount_residual_currency', 'line_ids.partner_id', 'partner_id', 'state')
    def _compute_entry_balance(self):
        for rec in self:
            contra_payment_id = self.env['account.payment'].search([('contra_move_id', '=', rec.id)], limit=1)
            payment_id = self.env['account.payment'].search([('move_id', '=', rec.id)], limit=1)
            if contra_payment_id:
                if rec.state == 'draft':
                    rec.set_entry_balance(contra_payment_id.move_id)
                else:
                    rec.set_entry_balance(rec, ar_ap=True)
            elif payment_id:
                rec.set_entry_balance(rec, ar_ap=False)
            else:
                rec.set_entry_balance(rec, ar_ap=True)


            # if rec.state != 'draft':
            #     self.set_entry_balance(rec)
            # else:
            #     contra_payment_id = self.env['account.payment'].search([('contra_move_id', '=', rec.id)], limit=1)
            #     if contra_payment_id:
            #         self.set_entry_balance(contra_payment_id.move_id)
            #     else:
            #         self.set_entry_balance(rec)
            # contra_payment_id = self.env['account.payment'].search([('contra_move_id', '=', rec.id)], limit=1)
            # if contra_payment_id:
            #     rec.entry_balance = sum(
            #         contra_payment_id.move_id.line_ids.filtered(lambda x: x.amount_residual != 0.0 and x.account_id.reconcile).mapped('amount_residual'))
            #     rec.entry_balance_currency = sum(
            #         contra_payment_id.move_id.line_ids.filtered(lambda x: x.amount_residual_currency != 0.0 and x.account_id.reconcile).mapped(
            #             'amount_residual_currency'))
            # else:
            #     rec.entry_balance = sum(rec.line_ids.filtered(lambda x: x.amount_residual != 0.0 and x.account_id.reconcile).mapped('amount_residual'))
            #     rec.entry_balance_currency = sum(
            #         rec.line_ids.filtered(lambda x: x.amount_residual_currency != 0.0 and x.account_id.reconcile).mapped('amount_residual_currency'))

    def compute_display_currency_id(self):
        for rec in self:
            if rec.line_ids:
                rec.display_currency_id = rec.line_ids[0].currency_id.id
            else:
                rec.display_currency_id = None
    def compute_display_payment(self):
        for rec in self:
            payment_ids = self.env['account.payment'].search([('contra_move_id', '=', rec.id)])
            if payment_ids:
                rec.display_payment_id = payment_ids[0].id
            else:
                rec.display_payment_id = None

    @api.depends('amount_total_in_currency_signed')
    def compute_display_amt(self):
        for rec in self:
            rec.display_amount = rec.amount_total_in_currency_signed

    def get_to_post_contra(self):
        move_ids = self.env['account.move']
        if self.state != 'posted':
            return 0.0

        pay_term_lines = self.line_ids\
            .filtered(lambda line: line.account_id.account_type in ('asset_receivable', 'liability_payable'))

        domain = [
            ('account_id', 'in', pay_term_lines.account_id.ids),
            ('parent_state', '=', 'draft'),
            ('partner_id', '=', self.commercial_partner_id.id),
            ('reconciled', '=', False),
            '|', ('amount_residual', '!=', 0.0), ('amount_residual_currency', '!=', 0.0),
        ]

        if self.is_inbound():
            domain.append(('balance', '<', 0.0))
        else:
            domain.append(('balance', '>', 0.0))

        for line in self.env['account.move.line'].search(domain):

            if line.currency_id == self.currency_id:
                # Same foreign currency.
                amount = abs(line.amount_residual_currency)
            else:
                # Different foreign currencies.
                amount = line.company_currency_id._convert(
                    abs(line.amount_residual),
                    self.currency_id,
                    self.company_id,
                    line.date,
                )

            if self.currency_id.is_zero(amount):
                continue
            move_ids += line.move_id
        return move_ids

    @api.depends('journal_id.is_contra_journal')
    def _compute_is_contra_journal(self):
        for move in self:
            move.is_contra_journal = bool(move.journal_id.is_contra_journal)

    def action_check_contra(self):
        return {
            'type': 'ir.actions.act_window',
            'name': 'Select Contra',
            'res_model': 'contra.check',
            'view_mode': 'form',
            'context': {
                'default_move_id': self.id,
            },
            'target': 'new',
            'views': [(self.env.ref('account_reconcile_contra.view_contra_check_wizard').id, 'form')],
        }


class AccountMoveLine(models.Model):
    _inherit = 'account.move.line'

    def _compute_account_id(self):
        res = super()._compute_account_id()
        for line in self:
            if line.move_id.move_type == 'out_invoice' and line.display_type == 'product':
                if line.move_id.partner_id and line.move_id.partner_id.property_account_income_account_id:
                    line.account_id = line.move_id.partner_id.property_account_income_account_id.id
        return res
