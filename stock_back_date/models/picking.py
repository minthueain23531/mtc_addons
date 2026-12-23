from collections import defaultdict

from odoo import api, fields, models


class StockPicking(models.Model):
    _inherit = 'stock.picking'

    back_date = fields.Datetime(
        string='Effective Date',
        copy=False,
        help='Date and time used for the stock move, valuation layer, and valuation journal entry.',
    )

    @api.onchange('scheduled_date')
    def _onchange_scheduled_date_set_back_date(self):
        if self.scheduled_date:
            self.back_date = self.scheduled_date

    @api.onchange('back_date')
    def _onchange_back_date(self):
        if self.back_date:
            self.move_ids.back_date = self.back_date

    def button_validate(self):
        pickings = self.filtered(lambda picking: picking.state not in ('done', 'cancel'))
        move_ids_by_date = defaultdict(list)
        for picking in pickings:
            effective_date = picking.back_date or picking.scheduled_date
            if effective_date:
                move_ids_by_date[effective_date].extend(picking.move_ids.ids)
        for effective_date, move_ids in move_ids_by_date.items():
            self.env['stock.move'].browse(move_ids).write({'back_date': effective_date})
        pickings.move_ids._validate_back_dates()

        res = super().button_validate()

        # Non-valuated moves do not create an SVL, so their effective date is
        # applied after Odoo has marked them as done. When a wizard is returned,
        # no move is changed because it is not done yet.
        done_moves = pickings.move_ids.filtered(lambda move: move.state == 'done' and move.back_date)
        done_moves._apply_back_date_to_stock_records()
        return res
