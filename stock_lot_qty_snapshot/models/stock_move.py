# -*- coding: utf-8 -*-

from odoo import api, fields, models


class StockMove(models.Model):
    _inherit = "stock.move"

    lot_qty_snapshot_ids = fields.One2many(
        "stock.lot.qty.snapshot",
        "stock_move_id",
        string="Lot Quantity Snapshots",
        copy=False,
        readonly=True,
    )

    def action_view_lot_balance(self):
        self.ensure_one()
        # self._sync_lot_qty_snapshots()
        return {
            "type": "ir.actions.act_window",
            "name": "Lot Balance",
            "res_model": "stock.lot.qty.snapshot",
            "view_mode": "list,form",
            "domain": [("stock_move_id", "=", self.id)],
            "context": {
                "create": False,
                "edit": False,
                "delete": False,
            },
            "target": "current",
        }

    @api.model_create_multi
    def create(self, vals_list):
        moves = super().create(vals_list)
        moves._sync_lot_qty_snapshots()
        return moves

    def write(self, vals):
        res = super().write(vals)

        if {
            "product_id",
            "location_id",
            "company_id",
            "move_line_ids",
            "lot_ids",
            "state",
        } & set(vals):
            self._sync_lot_qty_snapshots()

        return res

    def _sync_lot_qty_snapshots(self):
        Snapshot = self.env["stock.lot.qty.snapshot"]
        now = fields.Datetime.now()
        moves_to_sync = self.filtered(
            lambda move: (
                    move.state != "done"
                    or (
                            move.state == "done"
                            and move.origin_returned_move_id
                    )
            )
        )
        qty_by_move_lot = moves_to_sync._get_lot_stock_qty_values_by_move_lot()
        snapshots_to_unlink = Snapshot
        snapshots_to_create = []

        for move in moves_to_sync:
            lot_ids = move._get_lot_snapshot_lot_ids()
            if not move.product_id or not lot_ids:
                snapshots_to_unlink |= move.lot_qty_snapshot_ids
                continue

            snapshots_to_unlink |= move.lot_qty_snapshot_ids.filtered(
                lambda snapshot: snapshot.lot_id not in lot_ids
            )

            existing_by_lot = {
                snapshot.lot_id.id: snapshot
                for snapshot in move.lot_qty_snapshot_ids
            }
            for lot in lot_ids:
                qty_values = qty_by_move_lot.get((move.id, lot.id), {})
                if not qty_values:
                    qty_values = {
                        "quantity": 0.0,
                        "reserved_quantity": 0.0,
                        "available_quantity": 0.0,
                    }
                snapshot_vals = move._prepare_lot_qty_snapshot_vals(
                    lot,
                    qty_values,
                    now,
                )
                snapshot = existing_by_lot.get(lot.id)
                if snapshot:
                    snapshot._update_if_needed(snapshot_vals)
                elif move.id:
                    snapshots_to_create.append(snapshot_vals)

        if snapshots_to_unlink:
            snapshots_to_unlink.unlink()
        if snapshots_to_create:
            Snapshot.create(snapshots_to_create)

    def _prepare_lot_qty_snapshot_vals(self, lot, qty_values, snapshot_date):
        self.ensure_one()
        return {
            "stock_move_id": self.id,
            "product_id": self.product_id.id,
            "lot_id": lot.id,
            "location_id": self.location_id.id if self.location_id else False,
            "company_id": self.company_id.id or self.env.company.id,
            "product_uom_id": self.product_uom.id,
            "quantity": qty_values["quantity"],
            "reserved_quantity": qty_values["reserved_quantity"],
            "available_quantity": qty_values["available_quantity"],
            "snapshot_date": snapshot_date,
        }

    def _get_lot_snapshot_lot_ids(self):
        self.ensure_one()
        if not self.product_id:
            return self.env["stock.lot"]
        return self.lot_ids.filtered(lambda lot: lot.product_id == self.product_id)

    def _get_lot_stock_qty_values_by_move_lot(self):
        Quant = self.env["stock.quant"]
        qty_by_move_lot = {}
        grouped_moves = {}
        default_qty_values = {
            "quantity": 0.0,
            "reserved_quantity": 0.0,
            "available_quantity": 0.0,
        }

        for move in self.filtered(lambda stock_move: stock_move.product_id):
            lot_ids = move._get_lot_snapshot_lot_ids()
            if not lot_ids:
                continue
            key = (
                move.product_id.id,
                move.location_id.id if move.location_id else False,
                move.company_id.id if move.company_id else False,
            )
            grouped_moves.setdefault(key, self.env["stock.move"])
            grouped_moves[key] |= move
            for lot in lot_ids:
                qty_by_move_lot[(move.id, lot.id)] = dict(default_qty_values)

        for (product_id, location_id, company_id), moves in grouped_moves.items():
            lot_ids = self.env["stock.lot"]
            for move in moves:
                lot_ids |= move._get_lot_snapshot_lot_ids()
            domain = [
                ("product_id", "=", product_id),
                ("lot_id", "in", lot_ids.ids),
            ]
            if location_id:
                domain.append(("location_id", "child_of", location_id))
            else:
                domain.append(("location_id.usage", "=", "internal"))
            if company_id:
                domain.append(("company_id", "in", [False, company_id]))

            groups = Quant.read_group(
                domain,
                ["quantity:sum", "reserved_quantity:sum"],
                ["lot_id"],
            )
            qty_by_lot = {}
            for group in groups:
                lot_id = group["lot_id"][0]
                quantity = group["quantity"]
                reserved_quantity = group["reserved_quantity"]
                qty_by_lot[lot_id] = {
                    "quantity": quantity,
                    "reserved_quantity": reserved_quantity,
                    "available_quantity": quantity - reserved_quantity,
                }
            for move in moves:
                for lot in move._get_lot_snapshot_lot_ids():
                    qty_by_move_lot[(move.id, lot.id)] = qty_by_lot.get(
                        lot.id,
                        dict(default_qty_values),
                    )

        return qty_by_move_lot
