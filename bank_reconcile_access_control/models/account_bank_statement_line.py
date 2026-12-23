from odoo import _, models
from odoo.exceptions import UserError


class AccountBankStatementLine(models.Model):
    _inherit = 'account.bank.statement.line'

    _BANK_TRANSACTION_LOCKED_FIELDS = frozenset({
        'amount',
        'amount_currency',
        'currency_id',
        'date',
        'exchange_rate',
        'foreign_currency_id',
        'partner_id',
    })

    def write(self, vals):
        """Keep the transaction header immutable for non-accounting managers.

        A bank statement line is persisted as soon as the user clicks Add & New
        or Add & Close. Reconciliation itself can still be performed, but its
        source transaction must no longer be changed by a data-entry user.
        """
        protected_fields = self._BANK_TRANSACTION_LOCKED_FIELDS.intersection(vals)
        if protected_fields and not self.env.user.has_group('account.group_account_manager'):
            raise UserError(_(
                "Only Accounting Managers can modify the Date, Partner, or "
                "Amount of a saved Bank Transaction."
            ))
        return super().write(vals)
