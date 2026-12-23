from odoo import fields, models


class AccountMove(models.Model):
    _inherit = "account.move"

    purchase_stock_revaluation_id = fields.Many2one(
        "purchase.stock.revaluation",
        string="Purchase Stock Revaluation",
        copy=False,
        index=True,
        check_company=True,
        readonly=True,
    )
    purchase_stock_revaluation_source_id = fields.Many2one(
        "purchase.stock.revaluation",
        string="Purchase Stock Revaluation Source",
        copy=False,
        index=True,
        check_company=True,
        readonly=True,
    )
    # Compatibility fields for records made by version 18.0.1.0.0.
    purchase_price_revaluation_move_id = fields.Many2one(
        "account.move",
        string="Purchase Price Revaluation Entry",
        copy=False,
        index=True,
        check_company=True,
        readonly=True,
    )
    purchase_price_revaluation_source_bill_id = fields.Many2one(
        "account.move",
        string="Purchase Price Revaluation Source Bill",
        copy=False,
        index=True,
        check_company=True,
        readonly=True,
    )
    purchase_price_revaluation_count = fields.Integer(
        compute="_compute_purchase_price_revaluation_count",
    )

    def _compute_purchase_price_revaluation_count(self):
        for move in self:
            move.purchase_price_revaluation_count = int(
                bool(move.purchase_stock_revaluation_id)
            )

    def _post(self, soft=True):
        posted = super()._post(soft=soft)
        bills = posted.filtered(
            lambda move: move.move_type == "in_invoice"
            and not move.purchase_stock_revaluation_id
            and not move.purchase_stock_revaluation_source_id
            and not move.purchase_price_revaluation_source_bill_id
        )
        for bill in bills:
            bill._create_draft_purchase_stock_revaluation()
        return posted

    def button_draft(self):
        bills = self.filtered(
            lambda move: move.state == "posted"
            and move.move_type == "in_invoice"
            and move.purchase_stock_revaluation_id
        )
        revaluations = bills.purchase_stock_revaluation_id
        result = super().button_draft()
        cancellation_date = fields.Date.context_today(self)
        revaluations._cancel_revaluation(
            cancellation_date, clear_bill_link=True
        )
        return result

    def button_cancel(self):
        bills = self.filtered(
            lambda move: move.move_type == "in_invoice"
            and move.purchase_stock_revaluation_id
        )
        revaluations = bills.purchase_stock_revaluation_id
        result = super().button_cancel()
        cancellation_date = fields.Date.context_today(self)
        revaluations._cancel_revaluation(
            cancellation_date, clear_bill_link=True
        )
        return result

    def _create_draft_purchase_stock_revaluation(self):
        self.ensure_one()
        if self.purchase_stock_revaluation_id:
            return self.purchase_stock_revaluation_id
        eligible_lines = self.invoice_line_ids.filtered(
            lambda line: line._uses_location_purchase_price_revaluation()
        )
        if not eligible_lines:
            return self.env["purchase.stock.revaluation"]
        revaluation = self.env["purchase.stock.revaluation"].create({
            "mode": "auto",
            "bill_id": self.id,
        })
        revaluation.action_recompute()
        if not revaluation.line_ids:
            revaluation.unlink()
            return self.env["purchase.stock.revaluation"]
        self.purchase_stock_revaluation_id = revaluation
        return revaluation

    def _stock_account_prepare_anglo_saxon_in_lines_vals(self):
        """Suppress native Standard-cost variance only for eligible bill lines."""
        vals_list = super()._stock_account_prepare_anglo_saxon_in_lines_vals()
        eligible_pairs = {
            (line.move_id.id, line.product_id.id)
            for line in self.invoice_line_ids
            if line._uses_location_purchase_price_revaluation()
        }
        return [
            vals
            for vals in vals_list
            if (vals.get("move_id"), vals.get("product_id")) not in eligible_pairs
        ]

    def action_view_purchase_price_revaluation(self):
        self.ensure_one()
        if not self.purchase_stock_revaluation_id:
            return False
        return {
            "type": "ir.actions.act_window",
            "res_model": "purchase.stock.revaluation",
            "view_mode": "form",
            "res_id": self.purchase_stock_revaluation_id.id,
        }


class AccountMoveLine(models.Model):
    _inherit = "account.move.line"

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
    purchase_price_revaluation_kind = fields.Selection(
        [("closing", "Closing Inventory"), ("cogs", "Cost of Goods Sold")],
        copy=False,
        index=True,
        readonly=True,
    )
    purchase_price_revaluation_location_id = fields.Many2one(
        "stock.location", copy=False, index=True, check_company=True, readonly=True,
    )

    def _uses_location_purchase_price_revaluation(self):
        self.ensure_one()
        return bool(
            self.move_id.move_type == "in_invoice"
            and self.display_type == "product"
            and self.purchase_line_id
            and self.packing_list_line_id
            and self.product_id.is_storable
            and self.product_id.valuation == "real_time"
        )

    def _apply_price_difference(self):
        """Suppress native AVCO/FIFO variance only for eligible bill lines."""
        standard_lines = self.filtered(
            lambda line: not line._uses_location_purchase_price_revaluation()
        )
        if not standard_lines:
            return self.env["stock.valuation.layer"], self.env["account.move.line"]
        return super(AccountMoveLine, standard_lines)._apply_price_difference()
