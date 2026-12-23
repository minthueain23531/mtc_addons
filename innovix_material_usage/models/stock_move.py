# -*- coding: utf-8 -*-
from odoo import api, fields, models


class StockMove(models.Model):
    _inherit = 'stock.move'

    usage_line_id = fields.Many2one('material.usage.line', 'Material Usage Line')

    def _prepare_common_svl_vals(self):
        result = super()._prepare_common_svl_vals()
        if self.usage_line_id:
            result.update({'description': self.reference and '%s - %s' % (self.origin, self.reference) or self.product_id.name,})
        return result

    def _prepare_account_move_line(self, qty, cost, credit_account_id, debit_account_id, svl_id, description):
        if self.usage_line_id:
            debit_account_id = self.usage_line_id.account_id.id
        return super()._prepare_account_move_line(qty, cost, credit_account_id, debit_account_id, svl_id, description)

    def _prepare_account_move_vals(self, credit_account_id, debit_account_id, journal_id, qty, description, svl_id, cost):
        if self.usage_line_id:
            journal_id = self.usage_line_id.material_id.journal_id and self.usage_line_id.material_id.journal_id.id
        return super()._prepare_account_move_vals(credit_account_id, debit_account_id, journal_id, qty, description, svl_id, cost)

    def _generate_valuation_lines_data(self, partner_id, qty, debit_value, credit_value, debit_account_id, credit_account_id, svl_id, description):
        self.ensure_one()
        rslt = super()._generate_valuation_lines_data(partner_id, qty, debit_value, credit_value, debit_account_id, credit_account_id, svl_id, description)
        if self.usage_line_id:
            analytic_account_id = self.usage_line_id.analytic_account_id.id or False
            if analytic_account_id:
                rslt['debit_line_vals']['analytic_distribution'] = {analytic_account_id: 100}
        return rslt
