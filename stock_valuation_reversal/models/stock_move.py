from odoo import fields, models


class StockMove(models.Model):
    _inherit = "stock.move"

    valuation_reversal_source_move_id = fields.Many2one(
        "stock.move",
        string="Valuation Reversal Source Move",
        copy=False,
        index=True,
        check_company=True,
        readonly=True,
    )
    valuation_reversal_move_ids = fields.One2many(
        "stock.move",
        "valuation_reversal_source_move_id",
        string="Valuation Reversal Moves",
        readonly=True,
    )
    valuation_reversal_currency_id = fields.Many2one(
        related="company_id.currency_id",
        string="Reversal Currency",
        readonly=True,
    )
    valuation_reversal_target_value = fields.Monetary(
        string="Exact Reversal Value",
        currency_field="valuation_reversal_currency_id",
        copy=False,
        readonly=True,
    )
    valuation_reversal_adjustment_value = fields.Monetary(
        string="Reversal Adjustment",
        currency_field="valuation_reversal_currency_id",
        copy=False,
        readonly=True,
    )

    def _get_price_unit(self):
        prices = super()._get_price_unit()
        self.ensure_one()
        move = self.with_company(self.company_id)
        # Ordinary customer returns use current AVCO. Reversals retain source cost.
        if (
            move.product_id.cost_method == "average"
            and not move.picking_id.is_valuation_reversal
            and move.origin_returned_move_id
            and move.location_id.usage == "customer"
            and move._is_in()
        ):
            product = move.product_id.sudo()
            return {
                lot: (lot.sudo().with_company(move.company_id).standard_price
                      if product.lot_valuated and lot else product.standard_price)
                for lot in prices
            }
        return prices

    def _create_in_svl(self, forced_quantity=None):
        layers = super()._create_in_svl(forced_quantity=forced_quantity)
        self._apply_exact_reversal_before_accounting(layers)
        return layers

    def _create_out_svl(self, forced_quantity=None):
        layers = super()._create_out_svl(forced_quantity=forced_quantity)
        self._apply_exact_reversal_before_accounting(layers)
        return layers

    def _apply_exact_reversal_before_accounting(self, layers):
        """Correct new reversal SVLs before Odoo creates their journal entries."""
        reversal_moves = self.filtered(
            lambda move: move.picking_id.is_valuation_reversal
            and move.valuation_reversal_source_move_id
            and move.with_company(move.company_id).product_id.cost_method == "average"
        )
        if not reversal_moves:
            return

        layers_by_picking = {}
        for move in reversal_moves:
            move_layers = layers.filtered(lambda layer: layer.stock_move_id == move)
            if move_layers:
                layers_by_picking.setdefault(move.picking_id, {})[move.id] = move_layers

        for picking, reversal_layers_by_move in layers_by_picking.items():
            picking._apply_exact_reversal_valuation(
                moves=reversal_moves.filtered(lambda move: move.picking_id == picking),
                reversal_layers_by_move=reversal_layers_by_move,
                finalize=False,
            )
