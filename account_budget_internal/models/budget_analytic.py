from odoo import models, fields, api, _
from odoo.exceptions import ValidationError


class BudgetAnalytic(models.Model):
    _inherit = "budget.analytic"

    budget_type = fields.Selection(
        selection_add=[('asset_fixed', 'Fixed Asset'),
                       ('asset_non_current', 'Non-Current Assets'),
                       ('asset_cash', 'Cash and Bank'),
                       ("liability_current", "Current Liabilities"),
                       ("liability_non_current", "Non-current Liabilities"),
                       ("asset_current", "Current Assets"),
                       ("asset_receivable", "Receivable"),
                       ("asset_prepayments", "Prepayments")
                       ],
        ondelete={'asset_fixed': 'set default',
                  'asset_non_current': 'set default',
                  'asset_cash': 'set default',
                  'liability_current': 'set default',
                  'liability_non_current': 'set default',
                  'asset_current': 'set default',
                  'asset_receivable': 'set default',
                  'asset_prepayments': 'set default',
                  },  # 👈 cleanup policy
    )
