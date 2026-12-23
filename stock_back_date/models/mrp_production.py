from collections import defaultdict
from datetime import timedelta

from odoo import models


class MrpProduction(models.Model):
    _inherit = 'mrp.production'

    def _set_subcontract_back_date(self):
        """Propagate the receipt effective date before MO valuation is created."""
        move_ids_by_date = defaultdict(list)
        for production in self.filtered('subcontractor_id'):
            subcontract_moves = production._get_subcontract_move().filtered('back_date')
            if not subcontract_moves:
                continue

            # Odoo dates subcontract production moves one second before the
            # receipt moves for consistent traceability. Apply the same rule
            # before valuation layers and journal entries are generated.
            effective_date = min(subcontract_moves.mapped('back_date')) - timedelta(seconds=1)
            production_moves = (
                production.move_raw_ids | production.move_finished_ids
            ).filtered(lambda move: move.state not in ('done', 'cancel'))
            move_ids_by_date[effective_date].extend(production_moves.ids)
        moves = self.env['stock.move']
        for effective_date, move_ids in move_ids_by_date.items():
            dated_moves = self.env['stock.move'].browse(move_ids)
            dated_moves.write({'back_date': effective_date})
            moves |= dated_moves
        moves._validate_back_dates()

    def button_mark_done(self):
        self._set_subcontract_back_date()
        return super().button_mark_done()
