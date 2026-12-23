from odoo import api, fields, models, _, tools
from odoo.exceptions import ValidationError
from dateutil.relativedelta import relativedelta
import re
from datetime import date
from odoo.addons.dynamic_sequence_by_model.dynamic_sequence_by_model import (
    get_dynamic_sequence,
)


class AccountMove(models.Model):
    _inherit = 'account.move'

    _sequence_format_fiscal_range_regex = r"^(?P<prefix1>[A-Za-z]+)(?P<prefix2>[A-Za-z]+)(?P<prefix3>\d+)(?P<seq>\d{5})$"
    _sequence_format_purchase_regex = r"^(?P<prefix1>[A-Za-z]+)(?P<prefix2>\d+)(?P<seq>\d{5})$"

    @api.depends('state')
    def _compute_name(self):
        for move in self:
            # For invoices & bills, allow draft to stay as "/"
            if ((move.journal_id.type == 'sale' and move.move_type == 'out_invoice' and move.state == 'draft' and move.name == '/') or
                (move.journal_id.type == 'purchase' and move.move_type == 'in_invoice' and move.state == 'draft' and move.name == '/')):
                continue
            # For refunds, assign number immediately in draft
            if ((move.journal_id.type == 'sale' and move.move_type == 'out_refund' and move.state == 'draft' and move.name == '/') or
                (move.journal_id.type == 'purchase' and move.move_type == 'in_refund' and move.state == 'draft' and move.name == '/')):
                move.name = move._get_starting_sequence()
            elif ((move.journal_id.type in ['sale', 'purchase']) and move.state != 'draft' and move.name == '/'):
                move.name = move._get_starting_sequence()
            else:
                super()._compute_name()

    def action_post(self):
        for move in self:
            invoice_lines = move.invoice_line_ids
            if ((move.journal_id.type == 'sale' and move.move_type == 'out_invoice') or
                    (move.journal_id.type == 'purchase' and move.move_type == 'in_invoice') or
                    (move.journal_id.type == 'sale' and move.move_type == 'out_refund') or
                    (move.journal_id.type == 'purchase' and move.move_type == 'in_refund')
            ):
                move.name = move._get_starting_sequence()
            if invoice_lines and invoice_lines[0].payment_id:
                move._set_voucher_code()
        return super().action_post()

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

    def _must_check_constrains_date_sequence(self):
        # OVERRIDES sequence.mixin
        return False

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

    def _get_starting_sequence(self):
        self.ensure_one()

        prefix1 = self.journal_id.code
        fiscal_year = self._get_fiscal_year()

        # --- Payment Invoice ---
        # if self.move_type == 'entry':
        #     if self.name:
        #         return self.name
        #     def _get_last_payment_sequence(prefix):
        #         payment_move = self.env['account.move'].search([
        #             ('move_type', '=', 'entry'),
        #             ('name', 'like', f"{prefix}{fiscal_year}%"),
        #         ], order='name desc', limit=1)
        #         return payment_move
        #
        #     payment_prefix1 = 'DV'
        #     payment_prefix2 = 'CV'
        #     payment_prefix3 = 'VR'
        #     payment = self.invoice_line_ids[0].payment_id
        #     if payment.payment_type == 'outbound':
        #         last = _get_last_payment_sequence(payment_prefix1)
        #         seq = int(last.name[-5:]) + 1 if last and last.name != '/' else 1
        #         return f"{payment_prefix1}{fiscal_year}{seq:05d}"
        #     elif payment.payment_type == 'inbound' and payment.partner_type == 'customer':
        #         last = _get_last_payment_sequence(payment_prefix2)
        #         seq = int(last.name[-5:]) + 1 if last and last.name != '/' else 1
        #         return f"{payment_prefix2}{fiscal_year}{seq:05d}"
        #     elif payment.payment_type == 'inbound' and payment.partner_type == 'supplier':
        #         last = _get_last_payment_sequence(payment_prefix3)
        #         seq = int(last.name[-5:]) + 1 if last and last.name != '/' else 1
        #         return f"{payment_prefix3}{fiscal_year}{seq:05d}"

        # --- Sale Invoice ---
        if self.journal_id.type == 'sale' and self.move_type == 'out_invoice':
            prefix2 = 'A' if self.tax_type == 'tax' else 'B'
            prefix3 = fiscal_year
            last = self.env['account.move'].search([
                ('journal_id', '=', self.journal_id.id),
                ('move_type', '=', 'out_invoice'),
                ('name', 'like', f"{prefix1}{prefix2}{prefix3}%"),
            ], order='name desc', limit=1)

            seq = int(last.name[-5:]) + 1 if last and last.name != '/' else 1
            return f"{prefix1}{prefix2}{prefix3}{seq:05d}"

        # --- Purchase Bill ---
        if self.journal_id.type == 'purchase' and self.move_type == 'in_invoice':
            last = self.env['account.move'].search([
                ('journal_id', '=', self.journal_id.id),
                ('move_type', '=', 'in_invoice'),
                ('name', 'like', f"{prefix1}{fiscal_year}%"),
            ], order='name desc', limit=1)

            seq = int(last.name[-5:]) + 1 if last and last.name != '/' else 1
            return f"{prefix1}{fiscal_year}{seq:05d}"

        # --- Credit Note (Sale Refund) ---
        if self.journal_id.type == 'sale' and self.move_type == 'out_refund':
            prefix2 = 'A' if self.tax_type == 'tax' else 'B'
            last = self.env['account.move'].search([
                ('journal_id', '=', self.journal_id.id),
                ('move_type', '=', 'out_refund'),
                ('name', 'like', f"{prefix1}{prefix2}{fiscal_year}%"),
            ], order='name desc', limit=1)
            seq = int(last.name[-5:]) + 1 if last and last.name != '/' else 1
            return f"{prefix1}{prefix2}{fiscal_year}{seq:05d}"

        # --- Debit Note (Purchase Refund) ---
        if self.journal_id.type == 'purchase' and self.move_type == 'in_refund':
            last = self.env['account.move'].search([
                ('journal_id', '=', self.journal_id.id),
                ('move_type', '=', 'in_refund'),
                ('name', 'like', f"{prefix1}{fiscal_year}%"),
            ], order='name desc', limit=1)
            seq = int(last.name[-5:]) + 1 if last and last.name != '/' else 1
            return f"{prefix1}{fiscal_year}{seq:05d}"

        return super()._get_starting_sequence()

    @api.depends('move_type', 'origin_payment_id', 'statement_line_id')
    def _compute_journal_id(self):
        res = super()._compute_journal_id()
        for move in self:
            if move.move_type in ['out_refund', 'in_refund'] and move.journal_id:
                return_journal = self.env['account.journal'].search(
                                    [('type', '=', move.journal_id.type), ('is_return_journal', '=', True)], limit=1)
                move.journal_id = return_journal if return_journal else None
        return res


    # def _get_starting_sequence(self):
    #     self.ensure_one()
    #
    #     if self.journal_id.type == 'sale' and self.move_type == 'out_invoice':
    #
    #         # prefix1: journal code (e.g., INV)
    #         prefix1 = self.journal_id.code
    #
    #         # prefix2: partner short code
    #         prefix2 = ''
    #
    #         prefix2 = 'A' if self.tax_type == 'tax' else 'B'
    #
    #         # prefix3: fiscal year code
    #         prefix3 = self._get_fiscal_year()
    #
    #         # Search last invoice with same prefix1+prefix2+prefix3
    #         last_invoice = self.env['account.move'].search([
    #             ('journal_id', '=', self.journal_id.id),
    #             ('move_type', '=', 'out_invoice'),
    #             ('name', 'like', f"{prefix1}{prefix2}{prefix3}%"),
    #         ], order='name desc', limit=1)
    #
    #         if last_invoice and last_invoice.name and last_invoice.name != '/':
    #             # Extract numeric part and increment
    #             seq = int(last_invoice.name[-5:]) + 1
    #         else:
    #             seq = 1  # first invoice
    #
    #         seq_str = f"{seq:05d}"  # 5-digit sequence
    #
    #         return f"{prefix1}{prefix2}{prefix3}{seq_str}"
    #
    #     return super()._get_starting_sequence()


    # def _get_last_sequence_domain(self, relaxed=False):
    #     # Only apply custom logic for sale invoices
    #     if self.journal_id.type == 'sale' and self.move_type == 'out_invoice':
    #         prefix1 = self.journal_id.code
    #         prefix2 = self.partner_id.partner_type_id.type_code if self.partner_id.partner_type_id else ''
    #         prefix3 = self._get_fiscal_year()
    #         where_string = "WHERE journal_id = %(journal_id)s AND move_type = 'out_invoice' AND name LIKE %(custom_prefix)s"
    #         param = {
    #             'journal_id': self.journal_id.id,
    #             'custom_prefix': f"{prefix1}{prefix2}{prefix3}%",
    #         }
    #         return where_string, param
    #
    #     # For other move types (bills, refunds), use the default domain
    #     return super()._get_last_sequence_domain(relaxed=relaxed)
    #
    # def _get_sequence_date_range(self, reset):
    #     if self.journal_id.type == 'sale' and self.move_type == 'out_invoice' and reset == 'prefix2_prefix3':
    #         match = re.match(self._sequence_format_fiscal_range_regex, self[self._sequence_field] or '')
    #         if not match:
    #             # No previous number, start from 1
    #             return (date.today(), date.today(), None, 0)
    #         prefix1 = match.group('prefix1')
    #         prefix2 = match.group('prefix2')
    #         prefix3 = match.group('prefix3')
    #         sequence_prefix = f"{prefix1}{prefix2}{prefix3}"
    #         domain = [
    #             (self._sequence_field, 'like', f"{sequence_prefix}%"),
    #             ('id', '!=', self.id)
    #         ]
    #         last_same_combo = self.search(domain, order='sequence_number DESC', limit=1)
    #         last_number = last_same_combo.sequence_number if last_same_combo else 0
    #         return (date.today(), date.today(), sequence_prefix, last_number)
    #
    #     # For everything else (bills, refunds), do not interfere
    #     return super()._get_sequence_date_range(reset)
    #
    # def _get_sequence_format_param(self, previous):
    #     if not (self.journal_id.type == 'sale' and self.move_type == 'out_invoice'):
    #         return super()._get_sequence_format_param(previous)
    #     if not previous or previous == '/':
    #         return super()._get_sequence_format_param(previous)
    #
    #     sequence_number_reset = self._deduce_sequence_number_reset(previous)
    #     regex = self._sequence_fixed_regex
    #     if sequence_number_reset == 'year':
    #         regex = self._sequence_yearly_regex
    #     elif sequence_number_reset == 'year_range':
    #         regex = self._sequence_year_range_regex
    #     elif sequence_number_reset == 'month':
    #         regex = self._sequence_monthly_regex
    #     elif sequence_number_reset == 'year_range_month':
    #         regex = self._sequence_year_range_monthly_regex
    #     elif sequence_number_reset == 'prefix2_prefix3':
    #         regex = self._sequence_format_fiscal_range_regex
    #     elif sequence_number_reset == 'prefix2':
    #         regex = self._sequence_format_purchase_regex
    #
    #     match = re.match(regex, previous)
    #     if not match:
    #         return super()._get_sequence_format_param(previous)
    #
    #     format_values = match.groupdict()
    #     format_values['seq_length'] = len(format_values['seq'])
    #     format_values['year_length'] = len(format_values.get('year') or '')
    #     format_values['year_end_length'] = len(format_values.get('year_end') or '')
    #     for field in ('seq', 'year', 'month', 'year_end'):
    #         format_values[field] = int(format_values.get(field) or 0)
    #
    #     placeholders = re.findall(r'\b(prefix\d|seq|suffix\d?|year|year_end|month)\b', regex)
    #     format_str = ''.join(
    #         "{seq:0{seq_length}d}" if s == 'seq' else
    #         "{month:02d}" if s == 'month' else
    #         "{year:0{year_length}d}" if s == 'year' else
    #         "{year_end:0{year_end_length}d}" if s == 'year_end' else
    #         "{%s}" % s
    #         for s in placeholders
    #     )
    #     return format_str, format_values
    #
    # def _deduce_sequence_number_reset(self, name):
    #     # Sale Invoice
    #     if self.journal_id.type == 'sale' and self.move_type == 'out_invoice':
    #         if re.match(self._sequence_format_fiscal_range_regex, name or ''):
    #             return 'prefix2_prefix3'
    #         return 'never'
    #
    #     # Purchase Bill
    #     if self.journal_id.type == 'purchase' and self.move_type == 'in_invoice':
    #         if re.match(self._sequence_format_purchase_regex, name or ''):
    #             return 'prefix2'
    #         return 'never'
    #
    #     return super()._deduce_sequence_number_reset(name)

    # def _deduce_sequence_number_reset(self, name):
    #     # Only custom for sale invoices
    #     if self.journal_id.type == 'sale' and self.move_type == 'out_invoice':
    #         for regex, ret_val, requirements in [
    #             (self._sequence_format_fiscal_range_regex, 'prefix2_prefix3', ['seq', 'prefix2', 'prefix3'])
    #         ]:
    #             match = re.match(regex, name or '')
    #             if match and all(match.group(req) is not None for req in requirements):
    #                 return ret_val
    #         return 'never'  # fallback if regex doesn't match
    #
    #     # For bills, refunds, payments: default Odoo logic
    #     return super()._deduce_sequence_number_reset(name)




