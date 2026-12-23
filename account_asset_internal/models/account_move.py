# -*- coding: utf-8 -*-
from odoo import api, models, fields, _


class AccountMove(models.Model):
    _inherit = 'account.move'

    @api.depends('line_ids.asset_ids')
    def _compute_asset_ids(self):
        super()._compute_display_name()
        for record in self:
            record.asset_ids = record.line_ids.asset_ids
            asset_ids = record.line_ids.asset_ids.filtered(lambda x: x.asset_type == "purchase")

            record.count_asset = len(asset_ids)
            record.asset_id_display_name = _('Asset')
            record.draft_asset_exists = bool(record.asset_ids.filtered(lambda x: x.state == "draft"))

    def action_open_asset_ids(self):
        super().action_open_asset_ids()
        return self.asset_ids.filtered(lambda x: x.asset_type == "purchase").open_asset(['list', 'form'])
