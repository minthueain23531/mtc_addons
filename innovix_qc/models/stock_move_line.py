# -*- coding: utf-8 -*-

from odoo import models,api
import logging

_logger = logging.getLogger(__name__)

class StockMoveLine(models.Model):
    _inherit = 'stock.move.line'

    @api.model
    def name_search(self, name='', args=None, operator='ilike', limit=100):
        args = args or []
        records = self.search(args, limit=limit)
        result = []
        for line in records:
            product_name = line.product_id.display_name or ''
            lot_name = line.lot_id.name or line.lot_name or ''
            display = f"{product_name} [{lot_name}]" if lot_name else product_name
            result.append((line.id, display))
        return result

    def _compute_display_name(self):
        super()._compute_display_name()
        for line in self:
            product_name = line.product_id.display_name or ''
            lot_name = line.lot_id.name or line.lot_name or ''
            line.display_name = f"{product_name} [{lot_name}]" if lot_name else product_name
