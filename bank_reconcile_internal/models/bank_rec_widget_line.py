from odoo import fields, models


class BankRecWidgetLine(models.Model):
    _inherit = 'bank.rec.widget.line'

    account_id = fields.Many2one(
        comodel_name='account.account',
        compute='_compute_account_id',
        store=True,
        readonly=False,
        check_company=True,
        domain=[],
    )

    journal_entry_id = fields.Many2one(
        comodel_name='account.move',
        related='wizard_id.st_line_id.move_id',
        string='Journal Entry',
        readonly=True,
    )
