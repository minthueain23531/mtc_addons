# -*- coding: utf-8 -*-

from odoo import models


class MrpProduction(models.Model):
    _inherit = 'mrp.production'

    def _set_component_quantities_from_resupply(self):
        """Use the actual completed resupply quantity for each component."""
        for production in self:
            for component_move in production.move_raw_ids.filtered(
                lambda move: move.state not in ('cancel', 'done')
            ):
                resupply_moves = component_move.move_orig_ids.filtered(
                    lambda move: move.state == 'done'
                    and move.picking_id
                    and move.picking_id.picking_type_id.code == 'internal'
                    and move.location_dest_id.is_subcontracting_location
                )
                if not resupply_moves:
                    continue

                resupplied_quantity = sum(
                    resupply_move.product_uom._compute_quantity(
                        resupply_move.quantity,
                        component_move.product_uom,
                        rounding_method='HALF-UP',
                    )
                    for resupply_move in resupply_moves
                )
                component_move.quantity = resupplied_quantity

                component_move.picked = True
                component_move.manual_consumption = True

    def action_cancel(self):
        return super(
            MrpProduction,
            self.with_context(
                subcontract_productions_to_cancel=self.ids,
            ),
        ).action_cancel()
