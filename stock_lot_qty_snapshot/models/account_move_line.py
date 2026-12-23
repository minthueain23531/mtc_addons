# -*- coding: utf-8 -*-

from odoo import api, fields, models

class AccountMoveLine(models.Model):
    _inherit = "account.move.line"

    lot_qty_snapshot_ids = fields.One2many(
        "stock.lot.qty.snapshot",
        "account_line_id",
        string="Lot Quantity Snapshots",
        copy=False,
        readonly=True,
    )

    def action_view_lot_balance(self):
        self.ensure_one()
        self._sync_lot_qty_snapshots()
        return {
            "type": "ir.actions.act_window",
            "name": "Lot Balance",
            "res_model": "stock.lot.qty.snapshot",
            "view_mode": "list,form",
            "domain": [("account_line_id", "=", self.id)],
            "context": {
                "create": False,
                "edit": False,
                "delete": False,
            },
            "target": "current",
        }

    @api.model_create_multi
    def create(self, vals_list):
        lines = super().create(vals_list)
        lines._sync_lot_qty_snapshots()
        return lines

    def write(self, vals):
        res = super().write(vals)
        if {"product_id", "move_id"} & set(vals):
            self._sync_lot_qty_snapshots()
        return res

    def _sync_lot_qty_snapshots(self):
        Snapshot = self.env["stock.lot.qty.snapshot"]
        snapshot_vals_by_line_lot = (
            self._get_stock_move_snapshot_vals_by_line_lot()
        )

        snapshots_to_unlink = Snapshot
        snapshots_to_create = []

        for line in self:
            if not line.product_id:
                snapshots_to_unlink |= line.lot_qty_snapshot_ids
                continue

            lot_ids = line._get_lot_snapshot_lot_ids()

            # Do not delete existing credit-note snapshots when
            # source stock-move snapshots are unavailable.
            if not lot_ids and line.move_id.move_type == "out_refund":
                continue

            if not lot_ids:
                snapshots_to_unlink |= line.lot_qty_snapshot_ids
                continue

            snapshots_to_unlink |= line.lot_qty_snapshot_ids.filtered(
                lambda snapshot: snapshot.lot_id not in lot_ids
            )

            existing_by_lot = {
                snapshot.lot_id.id: snapshot
                for snapshot in line.lot_qty_snapshot_ids
            }

            for lot in lot_ids:
                snapshot_vals = snapshot_vals_by_line_lot.get(
                    (line.id, lot.id)
                )

                if not snapshot_vals:
                    continue

                snapshot = existing_by_lot.get(lot.id)

                if snapshot:
                    snapshot._update_if_needed(snapshot_vals)
                elif line.id:
                    snapshots_to_create.append(snapshot_vals)

        if snapshots_to_unlink:
            snapshots_to_unlink.unlink()

        if snapshots_to_create:
            Snapshot.create(snapshots_to_create)

    def _prepare_lot_qty_snapshot_vals(
            self,
            lot,
            qty_values,
            snapshot_date,
            stock_snapshot=False,
    ):
        self.ensure_one()

        return {
            "account_line_id": self.id,
            "product_id": self.product_id.id,
            "lot_id": lot.id,
            "location_id": (
                stock_snapshot.location_id.id
                if stock_snapshot and stock_snapshot.location_id
                else False
            ),
            "company_id": self.company_id.id or self.env.company.id,
            "product_uom_id": (
                stock_snapshot.product_uom_id.id
                if stock_snapshot and stock_snapshot.product_uom_id
                else self.product_id.uom_id.id
            ),
            "quantity": qty_values["quantity"],
            "reserved_quantity": qty_values["reserved_quantity"],
            "available_quantity": qty_values["available_quantity"],
            "snapshot_date": snapshot_date,
        }

    def _get_lot_snapshot_lot_ids(self):
        self.ensure_one()
        if not self.product_id:
            return self.env["stock.lot"]
        stock_moves = self._get_lot_snapshot_stock_moves()
        return stock_moves.lot_qty_snapshot_ids.filtered(
            lambda snapshot: snapshot.product_id == self.product_id
        ).lot_id

    def _get_lot_snapshot_stock_moves(self):
        self.ensure_one()

        if not self.product_id:
            return self.env["stock.move"]

        # Customer credit notes are linked to their return picking through
        # ``stock_picking_id``.  Standard customer invoices use the selected
        # delivery pickings in ``ref_picking_ids``.
        if self.move_id.move_type == "out_refund":
            pickings = self.move_id.stock_picking_id
        else:
            pickings = self.move_id.ref_picking_ids



        stock_moves = pickings.move_ids_without_package.filtered(
            lambda move:
            move.product_id == self.product_id
            and move.lot_ids
        )

        return stock_moves


    def _get_stock_move_snapshot_vals_by_line_lot(self):
        snapshot_vals_by_line_lot = {}

        fields_to_copy = (
            "quantity",
            "reserved_quantity",
            "available_quantity",
        )

        stock_moves_by_line = {}
        stock_moves_to_sync = self.env["stock.move"]

        for line in self.filtered(lambda aml: aml.product_id):
            stock_moves = line._get_lot_snapshot_stock_moves()

            if not stock_moves:
                continue

            stock_moves_by_line[line] = stock_moves

            stock_moves_to_sync |= stock_moves.filtered(
                lambda move: not move.lot_qty_snapshot_ids
            )

        if stock_moves_to_sync:
            stock_moves_to_sync._sync_lot_qty_snapshots()

        for line, stock_moves in stock_moves_by_line.items():

            stock_snapshots = stock_moves.mapped(
                "lot_qty_snapshot_ids"
            ).filtered(
                lambda snapshot: snapshot.product_id == line.product_id
            )

            stock_snapshots = stock_snapshots.sorted(
                key=lambda snapshot: (snapshot.snapshot_date, snapshot.id),
                reverse=True,
            )

            for stock_snapshot in stock_snapshots:

                key = (line.id, stock_snapshot.lot_id.id)

                if key in snapshot_vals_by_line_lot:
                    continue

                qty_values = {
                    field_name: stock_snapshot[field_name]
                    for field_name in fields_to_copy
                }

                snapshot_vals_by_line_lot[key] = (
                    line._prepare_lot_qty_snapshot_vals(
                        stock_snapshot.lot_id,
                        qty_values,
                        stock_snapshot.snapshot_date,
                        stock_snapshot,
                    )
                )

        return snapshot_vals_by_line_lot

    #for credit note
    def get_lot_details_for_report(self):
        self.ensure_one()

        lot_name = (self.lot_no or "").strip()

        if not lot_name:
            return []

        lot = self.env["stock.lot"].search([
            ("name", "=", lot_name),
            ("product_id", "=", self.product_id.id),
        ], limit=1)

        return [{
            "lot_name": lot_name,
            "quantity": self.onhand_qty_by_lot or 0.0,
            "uom": self.product_uom_id.name or "",
            "total_meter": lot.total_meter if lot else 0.0,
        }]
