from odoo import api, fields, models, _, tools
from odoo.exceptions import ValidationError
from dateutil.relativedelta import relativedelta
import re
from datetime import date
import calendar
from odoo.addons.dynamic_sequence_by_model.dynamic_sequence_by_model import (
    get_dynamic_sequence,
)


class AccountMove(models.Model):
    _inherit = 'account.move'

    # seq_fiscal_year = fields.Char('Fiscal Year', compute='compute_seq_fiscal_year', store=True)
    #
    # @api.depends('name', 'partner_id')
    # def compute_seq_fiscal_year(self):
    #     for rec in self:
    #         rec.seq_fiscal_year = self._get_fiscal_year()

    def action_post(self):
        for move in self:
            invoice_lines = move.invoice_line_ids
            if invoice_lines and invoice_lines[0].payment_id and not self.voucher_code:
                move._set_voucher_code()
        return super().action_post()

    def _set_voucher_code(self):
        if self.move_type == 'entry':
            payment_prefix1 = 'DV'
            payment_prefix2 = 'CV'
            payment_prefix3 = 'VR'
            payment = self.invoice_line_ids[0].payment_id
            if payment.payment_type == 'outbound':
                self.voucher_code = get_dynamic_sequence(self, payment_prefix1, '')
            elif payment.payment_type == 'inbound' and payment.partner_type == 'customer':
                self.voucher_code = get_dynamic_sequence(self, payment_prefix2, '')
            elif payment.payment_type == 'inbound' and payment.partner_type == 'supplier':
                self.voucher_code = get_dynamic_sequence(self, payment_prefix3, '')

    def _get_fiscal_year(self):
        prefix = ''
        effective_date = fields.Datetime.context_timestamp(self, fields.Datetime.now())
        account_fiscal_year = self.env['ir.model'].sudo().search([('model', '=', 'account.fiscal.year')], limit=1)
        if account_fiscal_year:
            fiscal_year = self.env['account.fiscal.year'].search(
                [('date_from', '<=', effective_date.strftime('%Y-%m-%d')),
                 ('date_to', '>=', effective_date.strftime('%Y-%m-%d'))], limit=1)
            default_fiscal_year = effective_date.strftime('%y') + (
                    effective_date + relativedelta(years=1)).strftime('%y')
            prefix = fiscal_year.name if fiscal_year else default_fiscal_year
        return prefix

    def _get_default_fiscal_year(self):
        fiscal_year = ''
        move_date = self.date or self.invoice_date or fields.Date.context_today(self)
        last_day = int(self.company_id.fiscalyear_last_day)
        last_month = int(self.company_id.fiscalyear_last_month)
        is_staggered_year = last_month != 12 or last_day != 31
        if is_staggered_year:
            max_last_day = calendar.monthrange(move_date.year, last_month)[1]
            last_day = min(last_day, max_last_day)
            if move_date > date(move_date.year, last_month, last_day):
                fiscal_year = "%s%s" % (move_date.strftime('%y'), (move_date + relativedelta(years=1)).strftime('%y'))
            else:
                fiscal_year = "%s%s" % ((move_date + relativedelta(years=-1)).strftime('%y'), move_date.strftime('%y'))
        if not fiscal_year:
            fiscal_year = self._get_fiscal_year()
        return fiscal_year

    def _get_starting_sequence(self):
        # EXTENDS account sequence.mixin
        sequence = super()._get_starting_sequence()
        self.ensure_one()
        sequence_format = self.journal_id.sequence_format
        if sequence_format:
            fiscal_year = self._get_default_fiscal_year()
            if sequence_format in ['seq_format_1']:
                prefix2 = 'A' if self.tax_type == 'tax' else 'B'
                sequence = "%s%s%s00000" % (self.journal_id.code, str(prefix2), str(fiscal_year))
            elif sequence_format in ['seq_format_2']:
                sequence = "%s%s00000" % (self.journal_id.code, str(fiscal_year))
            if self.journal_id.refund_sequence and self.move_type in ['out_refund', 'in_refund'] and self.journal_id.refund_initial_code:
                sequence = str(self.journal_id.refund_initial_code) + sequence
            if (self.journal_id.payment_sequence and self.origin_payment_id or self.env.context.get('is_payment')) and self.journal_id.payment_initial_code:
                sequence = str(self.journal_id.payment_initial_code) + sequence
        return sequence

    def _get_last_sequence_domain(self, relaxed=False):
        where_string, param = super()._get_last_sequence_domain(relaxed=relaxed)
        sequence_format = self.journal_id.sequence_format
        if sequence_format in ['seq_format_1']:
            tax_type = 'A' if self.tax_type == 'tax' else 'B'
            # where_string += ' AND seq_fiscal_year=%(seq_fiscal_year)s '
            # param.update({'seq_fiscal_year': self.seq_fiscal_year})
            where_string += ' AND tax_type=%(tax_type)s '
            param.update({'tax_type': self.tax_type})
        return where_string, param
