from odoo import api, fields, models


class BankRecWidget(models.Model):
    _inherit = 'bank.rec.widget'

    bank_transaction_edit_locked = fields.Boolean(
        compute='_compute_bank_transaction_edit_locked',
    )

    @api.depends('st_line_id')
    def _compute_bank_transaction_edit_locked(self):
        is_accounting_manager = self.env.user.has_group('account.group_account_manager')
        for widget in self:
            widget.bank_transaction_edit_locked = bool(widget.st_line_id) and not is_accounting_manager
