# -*- coding: utf-8 -*-

from odoo import api, fields, models


class PackingListsLine(models.Model):
    _inherit = "packing.lists.line"

    reserve_lot_snapshot_ids = fields.One2many(
        "stock.lot.qty.snapshot",
        "packing_line_id",
        string="Lot Quantity Snapshots",
        copy=False,
        readonly=True,
    )

    def action_view_lot_balance(self):
        self.ensure_one()
        # self._sync_reserve_lot_qty_snapshots()
        return {
            "type": "ir.actions.act_window",
            "name": "Lot Balance",
            "res_model": "stock.lot.qty.snapshot",
            "view_mode": "list,form",
            "domain": [("packing_line_id", "=", self.id)],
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
        lines._sync_reserve_lot_qty_snapshots()
        return lines

    def write(self, vals):
        res = super().write(vals)
        if {
            "reserve_lot_ids",
            "product_id",
            "packing_lists_id",
            "location_id",
        } & set(vals):
            self._sync_reserve_lot_qty_snapshots()
        return res

    def _sync_reserve_lot_qty_snapshots(self):
        Snapshot = self.env["stock.lot.qty.snapshot"]
        now = fields.Datetime.now()
        qty_by_line_lot = self._get_lot_stock_qty_values_by_line_lot()
        snapshots_to_unlink = Snapshot
        snapshots_to_create = []

        for line in self:
            if not line.product_id or not line.reserve_lot_ids:
                snapshots_to_unlink |= line.reserve_lot_snapshot_ids
                continue

            selected_lots = line.reserve_lot_ids
            snapshots_to_unlink |= line.reserve_lot_snapshot_ids.filtered(
                lambda snapshot: snapshot.lot_id not in selected_lots
            )

            existing_by_lot = {
                snapshot.lot_id.id: snapshot
                for snapshot in line.reserve_lot_snapshot_ids
            }
            for lot in selected_lots:
                qty_values = qty_by_line_lot.get((line.id, lot.id), {})
                if not qty_values:
                    qty_values = {
                        "quantity": 0.0,
                        "reserved_quantity": 0.0,
                        "available_quantity": 0.0,
                    }
                snapshot_vals = line._prepare_reserve_lot_qty_snapshot_vals(
                    lot,
                    qty_values,
                    now,
                )
                snapshot = existing_by_lot.get(lot.id)
                if snapshot:
                    snapshot._update_if_needed(snapshot_vals)
                elif line.id:
                    snapshots_to_create.append(snapshot_vals)

        if snapshots_to_unlink:
            snapshots_to_unlink.unlink()
        if snapshots_to_create:
            Snapshot.create(snapshots_to_create)

    def _prepare_reserve_lot_qty_snapshot_vals(self, lot, qty_values, snapshot_date):
        self.ensure_one()
        return {
            "packing_line_id": self.id,
            "product_id": self.product_id.id,
            "lot_id": lot.id,
            "location_id": self.location_id.id if self.location_id else False,
            "company_id": self.packing_lists_id.company_id.id or self.env.company.id,
            "product_uom_id": self.product_id.uom_id.id,
            "quantity": qty_values["quantity"],
            "reserved_quantity": qty_values["reserved_quantity"],
            "available_quantity": qty_values["available_quantity"],
            "snapshot_date": snapshot_date,
        }

    def _get_lot_stock_qty_values_by_line_lot(self):
        Quant = self.env["stock.quant"]
        qty_by_line_lot = {}
        grouped_lines = {}
        default_qty_values = {
            "quantity": 0.0,
            "reserved_quantity": 0.0,
            "available_quantity": 0.0,
        }

        for line in self.filtered(lambda pll: pll.product_id and pll.reserve_lot_ids):
            key = (
                line.product_id.id,
                line.location_id.id if line.location_id else False,
                line.packing_lists_id.company_id.id if line.packing_lists_id.company_id else False,
            )
            grouped_lines.setdefault(key, self.env["packing.lists.line"])
            grouped_lines[key] |= line
            for lot in line.reserve_lot_ids:
                qty_by_line_lot[(line.id, lot.id)] = dict(default_qty_values)

        for (product_id, location_id, company_id), lines in grouped_lines.items():
            lot_ids = lines.reserve_lot_ids.ids
            domain = [
                ("product_id", "=", product_id),
                ("lot_id", "in", lot_ids),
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
            for line in lines:
                for lot in line.reserve_lot_ids:
                    qty_by_line_lot[(line.id, lot.id)] = qty_by_lot.get(
                        lot.id,
                        dict(default_qty_values),
                    )

        return qty_by_line_lot
