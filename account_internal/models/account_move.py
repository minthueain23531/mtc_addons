from odoo import models,fields,api
from datetime import date, datetime,timedelta
from bs4 import BeautifulSoup
from odoo.addons.report_xlsx_helper.models.report_helper import ReportHelperMixin
from contextlib import contextmanager
from odoo.addons.dynamic_sequence_by_model.dynamic_sequence_by_model import (
    get_dynamic_sequence,
)


class AccountMove(models.Model,ReportHelperMixin):
    _inherit = 'account.move'
    _description = "Journal Entry"

    payment_method = fields.Selection([("cash", "Cash"),
                                     ("credit", "Credit")], string='Payment Method', compute='compute_term_values', store=True)
    price_term = fields.Char(string='Price Term')
    weighing = fields.Char(string='Weighing')
    term_locations = fields.Char(string="Stock Location")
    term_delivery = fields.Char('Term Delivery')

    loading_at = fields.Char(string="loading at")
    unloading_at = fields.Char(string="Unloading to")
    tc_info = fields.Char(string="TC")
    other_service = fields.Char(string="Other Service")
    contact_info = fields.Char(string="Contact Info")
    truck_info = fields.Char(string="Truck Info")
    sales_types_id = fields.Many2one('sales.types', string='Sales Types')
    industry_ids = fields.Many2many(
        'res.partner.industry',
        string="Industry")
    employee_id = fields.Many2one('hr.employee', string="Sale Person")
    backup_data_ref = fields.Char(string="Back Data Ref", tracking=True)
    voucher_code = fields.Char('Voucher Code')
    exchange_payment_ids = fields.Many2many(
        'account.payment',
        'account_move_exchange_payment_rel',
        'exchange_move_id',
        'payment_id',
        string='Related Payment No.',
        readonly=True,
        copy=False,
    )
    exchange_source_move_ids = fields.Many2many(
        'account.move',
        'account_move_exchange_source_move_rel',
        'exchange_move_id',
        'source_move_id',
        string='Related Bill / Invoice No.',
        readonly=True,
        copy=False,
    )
    is_sale_return = fields.Boolean(
        string="Is Sale Return",
        compute="_compute_is_sale_return",
        store=True
    )

    @api.depends('move_type', 'invoice_origin', 'line_ids.sale_line_ids')
    def _compute_is_sale_return(self):
        for move in self:
            is_return = False
            if move.move_type == 'out_refund':
                if move.invoice_line_ids.mapped('sale_line_ids') or (
                        move.invoice_origin and 'SORB' in move.invoice_origin):
                    is_return = True
            move.is_sale_return = is_return

    def _store_exchange_reconciliation_sources(self):
        """Persist the documents that caused an automatic exchange entry.

        This is called only after Odoo has created and reconciled an exchange
        difference move.  The source is the standard full reconciliation, not
        a custom payment or reconciliation workflow.
        """
        invoice_types = {
            'out_invoice', 'out_refund', 'out_receipt',
            'in_invoice', 'in_refund', 'in_receipt',
        }
        for exchange_move in self:
            reconciled_lines = exchange_move.line_ids.mapped(
                'full_reconcile_id.reconciled_line_ids'
            )
            related_moves = reconciled_lines.move_id - exchange_move
            # A payment can produce a partial exchange difference before the
            # document is fully reconciled. In that case Odoo links the source
            # lines through account.partial.reconcile.exchange_move_id rather
            # than full_reconcile_id.
            exchange_partials = self.env['account.partial.reconcile'].search([
                ('exchange_move_id', '=', exchange_move.id),
            ])
            related_moves |= (
                exchange_partials.debit_move_id.move_id
                | exchange_partials.credit_move_id.move_id
            ) - exchange_move
            payments = related_moves.mapped('origin_payment_id')
            source_moves = related_moves.filtered(
                lambda move: move.move_type in invoice_types
            )
            reference_parts = [
                *(payment.name for payment in payments),
                *(source_move.name for source_move in source_moves),
            ]
            reference_parts = [
                part for part in reference_parts if part and part != '/'
            ]
            existing_reference_parts = [
                part.strip() for part in (exchange_move.ref or '').split(',') if part.strip()
            ]
            reference = ', '.join(dict.fromkeys(
                existing_reference_parts + reference_parts
            ))

            values = {
                'exchange_payment_ids': [(6, 0, payments.ids)],
                'exchange_source_move_ids': [(6, 0, source_moves.ids)],
            }
            if reference != (exchange_move.ref or ''):
                values['ref'] = reference
            exchange_move.write(values)

    def get_remaining_balance(self):
        balance = 0.0
        if self.state != 'posted':
            return 0.0
        # line_ids = self.line_ids.filtered(lambda x: x.account_id.account_type in ('asset_receivable', 'liability_payable') and x.parent_state == 'posted' and x.partner_id == self.commercial_partner_id and (x.amount_residual != x.balance) and (x.amount_residual != 0.0 or x.amount_residual_currency != 0.0))
        line_ids = self.line_ids.filtered(lambda x: x.account_id.reconcile and x.parent_state == 'posted' and x.partner_id == self.commercial_partner_id)
        if line_ids:
            balance = sum(line_ids.mapped('amount_residual_currency'))
        return balance

    @api.depends('invoice_payment_term_id')
    def compute_term_values(self):
        for rec in self:
            payment_method = 'credit'
            if rec.invoice_payment_term_id:
                if rec.invoice_payment_term_id.name == 'Immediate Payment':
                    payment_method = 'cash'
            rec.payment_method = payment_method

    # for report_py3o
    def get_print_time(self):
        utc_now = datetime.utcnow()
        real_time = utc_now + timedelta(hours=6, minutes=30)
        return real_time.strftime("%H:%M:%S")

    def _get_payment_data(self):
        names = []

        invoice_payments = self.invoice_payments_widget
        if invoice_payments and isinstance(invoice_payments, dict):
            content = invoice_payments.get('content', [])
            for item in content:
                reconcile_amount = item.get('amount')
                reconcile_date = item.get('date')
                names.append({
                    'amount': reconcile_amount,
                    'date': reconcile_date
                })

        return names

    def _change_html_to_char(self):
        term = self.narration
        if term:
            soup = BeautifulSoup(term, 'html.parser')
            plain_text_term = soup.get_text()
            return plain_text_term

    @contextmanager
    def _sync_dynamic_lines(self, container):
        with super()._sync_dynamic_lines(container):
            yield
            self._sync_receivable_analytic_distribution()

    def _sync_receivable_analytic_distribution(self):
        for move in self:
            if move.move_type not in ('out_invoice', 'in_invoice'):
                continue

            analytic_distribution_dict = {}
            product_lines = move.invoice_line_ids.filtered(
                lambda l: l.display_type == 'product' and l.analytic_distribution
            )

            for line in product_lines:
                for analytic_id, percent in line.analytic_distribution.items():
                    analytic_distribution_dict[analytic_id] = analytic_distribution_dict.get(analytic_id, 0) + percent

            if not analytic_distribution_dict:
                continue

            # Adjust to 100%
            # total = sum(analytic_distribution_dict.values())
            # if total:
            #     analytic_distribution_dict = {k: v / total * 100 for k, v in analytic_distribution_dict.items()}

            filtered_lines = move.line_ids.filtered(
                lambda l: l.display_type not in ('product', 'line_note', 'line_section')
            )

            for fl in filtered_lines:
                fl.analytic_distribution = analytic_distribution_dict
    #
    # @api.model_create_multi
    # def create(self, vals_list):
    #     for val in vals_list:
    #         if not val["move_type"] == 'entry' or not val["invoice_line_ids"]:
    #             continue
    #         payment = val["invoice_line_ids"][0].payment_id
    #         payment_prefix1 = 'DV'
    #         payment_prefix2 = 'CV'
    #         payment_prefix3 = 'VR'
    #         if payment.payment_type == 'outbound':
    #             val["voucher_code"] = get_dynamic_sequence(val, payment_prefix1, '')
    #         elif payment.payment_type == 'inbound' and payment.partner_type == 'customer':
    #             val["voucher_code"] = get_dynamic_sequence(val, payment_prefix2, '')
    #         elif payment.payment_type == 'inbound' and payment.partner_type == 'supplier':
    #             val["voucher_code"] = get_dynamic_sequence(val, payment_prefix3, '')
    #
    #
    #     return super().create(vals_list)


