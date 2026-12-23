# -*- coding: utf-8 -*-

from odoo import models


class PackingLists(models.Model):
    _inherit = "packing.lists"

    def write(self, vals):
        res = super().write(vals)
        if {"location_id", "company_id"} & set(vals):
            self.packing_lists_line_ids._sync_reserve_lot_qty_snapshots()
        return res
