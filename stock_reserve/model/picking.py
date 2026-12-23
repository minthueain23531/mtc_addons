# -*- coding: utf-8 -*-

from odoo import api, fields, models, _
from odoo.exceptions import ValidationError


class Picking(models.Model):
    _inherit = "stock.picking"

    stock_reserve_ids = fields.Many2many('stock.reserve', string="Reserves", copy=False)

    def action_assign(self):
        for rec in self:
            if rec.stock_reserve_ids:
                reserve_ids = rec.stock_reserve_ids.filtered(
                    lambda m: m.reserve_state in [
                        'assigned',
                        'confirmed',
                        'partially_available',
                        'done'
                    ] and m.state == 'approved'
                )

                if len(rec.stock_reserve_ids) == len(reserve_ids):
                    reserve_ids.action_release_reserve()

        res = super(
            Picking,
            self.with_context(check_internal_availability=True)
        ).action_assign()

        return res
