from odoo import fields, models


class StockValuationLayer(models.Model):
    _inherit = "stock.valuation.layer"

    valuation_reversal_source_svl_id = fields.Many2one(
        "stock.valuation.layer",
        string="Reversal Source Valuation Layer",
        copy=False,
        index=True,
        check_company=True,
        readonly=True,
    )
    valuation_reversal_svl_ids = fields.One2many(
        "stock.valuation.layer",
        "valuation_reversal_source_svl_id",
        string="Reversal Valuation Layers",
        readonly=True,
    )
    is_valuation_reversal_adjustment = fields.Boolean(
        string="Exact Reversal Adjustment",
        copy=False,
        index=True,
        readonly=True,
    )

