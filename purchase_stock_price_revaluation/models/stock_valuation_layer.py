from odoo import fields, models


class StockValuationLayer(models.Model):
    _inherit = "stock.valuation.layer"

    purchase_price_revaluation_bill_id = fields.Many2one(
        "account.move", copy=False, index=True, check_company=True, readonly=True,
    )
    purchase_price_revaluation_bill_line_id = fields.Many2one(
        "account.move.line", copy=False, index=True, check_company=True, readonly=True,
    )
    purchase_stock_revaluation_line_id = fields.Many2one(
        "purchase.stock.revaluation.line",
        copy=False,
        index=True,
        check_company=True,
        readonly=True,
    )
    purchase_price_revaluation_location_id = fields.Many2one(
        "stock.location", copy=False, index=True, check_company=True, readonly=True,
    )
