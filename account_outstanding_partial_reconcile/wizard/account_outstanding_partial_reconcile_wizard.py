from odoo import _, api, fields, models
from odoo.exceptions import UserError, ValidationError
from odoo.tools import float_compare


class AccountOutstandingPartialReconcileWizard(models.TransientModel):
    _name = "account.outstanding.partial.reconcile.wizard"
    _description = "Outstanding Partial Reconcile Wizard"

    move_id = fields.Many2one(
        "account.move",
        string="Invoice/Bill",
        required=True,
        readonly=True,
    )
    outstanding_line_id = fields.Many2one(
        "account.move.line",
        string="Outstanding Journal Item",
        required=True,
        readonly=True,
    )
    outstanding_move_id = fields.Many2one(
        "account.move",
        string="Outstanding Move",
        related="outstanding_line_id.move_id",
        readonly=True,
    )
    payment_id = fields.Many2one(
        "account.payment",
        string="Payment",
        related="outstanding_line_id.payment_id",
        readonly=True,
    )
    currency_id = fields.Many2one(
        "res.currency",
        string="Currency",
        related="move_id.currency_id",
        readonly=True,
    )
    company_currency_id = fields.Many2one(
        "res.currency",
        string="Company Currency",
        related="move_id.company_currency_id",
        readonly=True,
    )
    outstanding_amount = fields.Monetary(
        string="Total Outstanding Amount",
        currency_field="currency_id",
        compute="_compute_amounts",
    )
    invoice_residual_amount = fields.Monetary(
        string="Invoice Residual Amount",
        currency_field="currency_id",
        compute="_compute_amounts",
    )
    max_amount = fields.Monetary(
        string="Maximum Amount",
        currency_field="currency_id",
        compute="_compute_amounts",
    )
    amount = fields.Monetary(
        string="Amount",
        currency_field="currency_id",
        required=True,
    )

    @api.depends(
        "move_id.amount_residual",
        "outstanding_line_id.amount_residual",
        "outstanding_line_id.amount_residual_currency",
    )
    def _compute_amounts(self):
        for wizard in self:
            outstanding_amount = 0.0
            if wizard.move_id and wizard.outstanding_line_id:
                outstanding_amount = wizard._get_outstanding_amount_in_invoice_currency()
            invoice_residual = abs(wizard.move_id.amount_residual) if wizard.move_id else 0.0
            wizard.outstanding_amount = outstanding_amount
            wizard.invoice_residual_amount = invoice_residual
            wizard.max_amount = min(outstanding_amount, invoice_residual) if outstanding_amount else invoice_residual

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get("amount"):
                continue
            move = self.env["account.move"].browse(vals.get("move_id")).exists()
            outstanding_line = self.env["account.move.line"].browse(vals.get("outstanding_line_id")).exists()
            if move and outstanding_line:
                vals["amount"] = self._get_default_amount(move, outstanding_line)
        records = super().create(vals_list)
        return records

    @api.constrains("amount")
    def _check_amount(self):
        for wizard in self:
            wizard._validate_amount()

    def action_confirm(self):
        self.ensure_one()
        self.move_id._check_outstanding_partial_reconcile_lines(self.outstanding_line_id)
        self._validate_amount()

        if self._amount_reaches_normal_reconcile_amount():
            self.move_id.js_assign_outstanding_line(self.outstanding_line_id.id)
            return {"type": "ir.actions.act_window_close"}

        self._create_partial_reconcile_for_amount()
        return {"type": "ir.actions.act_window_close"}

    def _validate_amount(self):
        self.ensure_one()
        currency = self.currency_id
        if not currency or currency.compare_amounts(self.amount, 0.0) <= 0:
            raise ValidationError(_("Amount must be greater than 0."))
        if currency.compare_amounts(self.amount, self.outstanding_amount) > 0:
            raise ValidationError(_("Amount cannot be greater than the outstanding amount."))
        if currency.compare_amounts(self.amount, self.invoice_residual_amount) > 0:
            raise ValidationError(_("Amount cannot be greater than the invoice residual amount."))

    def _amount_reaches_normal_reconcile_amount(self):
        self.ensure_one()
        return self.currency_id.compare_amounts(self.amount, self.max_amount) == 0

    def _get_outstanding_amount_in_invoice_currency(self):
        self.ensure_one()
        return self._get_outstanding_amount_for_move(self.move_id, self.outstanding_line_id)

    @api.model
    def _get_default_amount(self, move, outstanding_line):
        outstanding_amount = self._get_outstanding_amount_for_move(move, outstanding_line)
        invoice_residual = abs(move.amount_residual)
        return min(outstanding_amount, invoice_residual) if outstanding_amount else invoice_residual

    @api.model
    def _get_outstanding_amount_for_move(self, move, line):
        if line.currency_id == move.currency_id:
            return abs(line.amount_residual_currency)
        return line.company_currency_id._convert(
            abs(line.amount_residual),
            move.currency_id,
            move.company_id,
            line.date,
        )

    def _create_partial_reconcile_for_amount(self):
        self.ensure_one()
        remaining_amount = self.amount
        outstanding_line = self.outstanding_line_id
        invoice_lines = self.move_id._get_outstanding_partial_reconcile_invoice_lines(outstanding_line)

        for invoice_line in invoice_lines.sorted(lambda line: (line.date_maturity or line.date, line.id)):
            if self.currency_id.is_zero(remaining_amount):
                break
            line_amount = self._get_invoice_line_residual_in_invoice_currency(invoice_line)
            amount_to_apply = min(remaining_amount, line_amount)
            if self.currency_id.is_zero(amount_to_apply):
                continue
            self._create_partial_reconcile(invoice_line, outstanding_line, amount_to_apply)
            remaining_amount -= amount_to_apply
            outstanding_line.invalidate_recordset(["amount_residual", "amount_residual_currency", "reconciled"])

        if not self.currency_id.is_zero(remaining_amount):
            raise UserError(_("The amount could not be fully reconciled. Please reload the invoice and try again."))

    def _get_invoice_line_residual_in_invoice_currency(self, line):
        self.ensure_one()
        if line.currency_id == self.currency_id:
            return abs(line.amount_residual_currency)
        return line.company_currency_id._convert(
            abs(line.amount_residual),
            self.currency_id,
            self.move_id.company_id,
            line.date,
        )

    def _create_partial_reconcile(self, invoice_line, outstanding_line, amount):
        debit_line, credit_line = self._get_debit_credit_lines(invoice_line, outstanding_line)
        company_amount = min(
            self._convert_invoice_currency_to_company(amount),
            abs(debit_line.amount_residual),
            abs(credit_line.amount_residual),
        )
        if self.company_currency_id.is_zero(company_amount):
            raise UserError(_("The selected lines have no remaining amount to reconcile."))
        vals = {
            "debit_move_id": debit_line.id,
            "credit_move_id": credit_line.id,
            "amount": company_amount,
            "debit_amount_currency": self._convert_invoice_currency_to_line_currency(amount, debit_line, company_amount),
            "credit_amount_currency": self._convert_invoice_currency_to_line_currency(amount, credit_line, company_amount),
        }
        self.env["account.partial.reconcile"].create(vals)

    def _get_debit_credit_lines(self, invoice_line, outstanding_line):
        lines = invoice_line | outstanding_line
        debit_lines = lines.filtered(lambda line: line.balance > 0.0 or line.amount_currency > 0.0)
        credit_lines = lines.filtered(lambda line: line.balance < 0.0 or line.amount_currency < 0.0)
        if len(debit_lines) != 1 or len(credit_lines) != 1:
            raise UserError(_("The selected lines cannot be partially reconciled together."))
        return debit_lines, credit_lines

    def _convert_invoice_currency_to_company(self, amount):
        self.ensure_one()
        if self.currency_id == self.company_currency_id:
            return self.company_currency_id.round(amount)
        return self.currency_id._convert(
            amount,
            self.company_currency_id,
            self.move_id.company_id,
            self.outstanding_line_id.date,
        )

    def _convert_invoice_currency_to_line_currency(self, amount, line, company_amount):
        self.ensure_one()
        if line.currency_id == self.currency_id:
            converted_amount = amount
        elif line.currency_id == self.company_currency_id:
            converted_amount = company_amount
        else:
            converted_amount = self.currency_id._convert(
                amount,
                line.currency_id,
                self.move_id.company_id,
                self.outstanding_line_id.date,
            )

        residual = abs(line.amount_residual_currency)
        if float_compare(converted_amount, residual, precision_rounding=line.currency_id.rounding) > 0:
            converted_amount = residual
        return line.currency_id.round(converted_amount)
