# -*- coding: utf-8 -*-

from odoo import models


class StockMove(models.Model):
    _inherit = 'stock.move'

    def _get_subcontract_resupply_receipt(self):
        self.ensure_one()
        return self.group_id.subcontract_resupply_receipt_id

    def _key_assign_picking(self):
        self.ensure_one()
        receipt = self._get_subcontract_resupply_receipt()
        if not receipt:
            return super()._key_assign_picking()
        return (
            'subcontract_resupply_receipt',
            receipt,
            self.location_id,
            self.location_dest_id,
            self.picking_type_id,
            self.partner_id,
        )

    def _assign_picking(self):
        resupply_moves = self.filtered(
            lambda move: move.group_id.subcontract_resupply_receipt_id
        )
        moves_by_group = resupply_moves.grouped('group_id')

        result = super()._assign_picking()

        for group, moves in moves_by_group.items():
            moves.filtered(lambda move: move.group_id != group).write({
                'group_id': group.id,
            })
        return result

    def _search_picking_for_assignation_domain(self):
        self.ensure_one()
        receipt = self._get_subcontract_resupply_receipt()
        if not receipt:
            return super()._search_picking_for_assignation_domain()
        return [
            ('subcontract_resupply_receipt_id', '=', receipt.id),
            ('location_id', '=', self.location_id.id),
            ('location_dest_id', '=', self.location_dest_id.id),
            ('picking_type_id', '=', self.picking_type_id.id),
            ('company_id', '=', self.company_id.id),
            ('partner_id', '=', self.partner_id.id),
            ('printed', '=', False),
            ('state', 'in', [
                'draft', 'confirmed', 'waiting', 'partially_available', 'assigned'
            ]),
        ]

    def _get_new_picking_values(self):
        vals = super()._get_new_picking_values()
        receipts = self.group_id.subcontract_resupply_receipt_id
        if len(receipts) != 1:
            return vals

        purchases = receipts.move_ids.purchase_line_id.order_id
        vals.update({
            'group_id': False,
            'subcontract_resupply_receipt_id': receipts.id,
            'subcontract_resupply_purchase_id': (
                purchases.id if len(purchases) == 1 else False
            ),
        })
        return vals

    def _prepare_merge_moves_distinct_fields(self):
        fields = super()._prepare_merge_moves_distinct_fields()
        if (
            'group_id' not in fields
            and self.group_id.subcontract_resupply_receipt_id
        ):
            fields.append('group_id')
        return fields
