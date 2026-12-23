from odoo import models, fields, api


class AccountMoveReversal(models.TransientModel):
    _inherit = 'account.move.reversal'

    @api.depends('move_ids')
    def _compute_journal_id(self):
        for record in self:
            if record.journal_id:
                record.journal_id = record.journal_id
            else:
                journals = record.move_ids.journal_id.filtered(lambda x: x.active)
                if journals:
                    return_journal = self.env['account.journal'].search(
                        [('type', '=', journals[0].type), ('is_return_journal', '=', True)], limit=1)
                    record.journal_id = return_journal if return_journal else None
                else:
                    record.journal_id = None
