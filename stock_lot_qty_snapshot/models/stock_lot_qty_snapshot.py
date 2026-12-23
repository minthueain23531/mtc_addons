# -*- coding: utf-8 -*-

from odoo import fields, models


class StockLotQtySnapshot(models.Model):
    _name = "stock.lot.qty.snapshot"
    _description = "Stock Lot Quantity Snapshot"
    _order = "sale_line_id, packing_line_id, account_line_id, stock_move_id, lot_id, id"

    sale_line_id = fields.Many2one(
        "sale.order.line",
        string="Sale Order Line",
        ondelete="cascade",
        index=True,
    )
    order_id = fields.Many2one(
        "sale.order",
        string="Sale Order",
        related="sale_line_id.order_id",
        store=True,
        index=True,
    )
    packing_line_id = fields.Many2one(
        "packing.lists.line",
        string="Packing List Line",
        ondelete="cascade",
        index=True,
    )
    packing_id = fields.Many2one(
        "packing.lists",
        string="Packing List",
        related="packing_line_id.packing_lists_id",
        store=True,
        index=True,
    )
    account_line_id = fields.Many2one(
        "account.move.line",
        string="Invoice Line",
        ondelete="cascade",
        index=True,
    )
    account_move_id = fields.Many2one(
        "account.move",
        string="Invoice",
        related="account_line_id.move_id",
        store=True,
        index=True,
    )
    stock_move_id = fields.Many2one(
        "stock.move",
        string="Stock Move",
        ondelete="cascade",
        index=True,
    )
    picking_id = fields.Many2one(
        "stock.picking",
        string="Picking",
        related="stock_move_id.picking_id",
        store=True,
        index=True,
    )
    product_id = fields.Many2one(
        "product.product",
        string="Product",
        required=True,
        index=True,
    )
    lot_id = fields.Many2one(
        "stock.lot",
        string="Lot/Serial Number",
        required=True,
        index=True,
    )
    location_id = fields.Many2one(
        "stock.location",
        string="Location",
        index=True,
    )
    company_id = fields.Many2one(
        "res.company",
        string="Company",
        default=lambda self: self.env.company,
        index=True,
    )
    product_uom_id = fields.Many2one(
        "uom.uom",
        string="Unit of Measure",
    )
    quantity = fields.Float(
        string="On Hand Qty",
        digits="Product Unit of Measure",
    )
    reserved_quantity = fields.Float(
        string="Reserved Qty",
        digits="Product Unit of Measure",
    )
    available_quantity = fields.Float(
        string="Available Qty",
        digits="Product Unit of Measure",
    )
    snapshot_date = fields.Datetime(
        string="Snapshot Date",
        default=fields.Datetime.now,
        required=True,
    )
    total_meter = fields.Float(string='Total Meter', digits='Product Unit of Measure', default=0.0,related='lot_id.total_meter')
    meter_pr_mt = fields.Float(string='Meter/MT', digits='Product Unit of Measure', default=0.0,related='lot_id.meter_pr_mt')
    total_ft = fields.Float(string='Total Ft', digits='Product Unit of Measure', default=0.0,related='lot_id.total_ft')
    ft_per_mt = fields.Float(string='Ft/MT', digits='Product Unit of Measure', default=0.0,related='lot_id.ft_per_mt')

    _sql_constraints = [
        (
            "sale_line_lot_unique",
            "unique(sale_line_id, lot_id)",
            "Each lot can only have one stock quantity snapshot per sale order line.",
        ),
        (
            "packing_line_lot_unique",
            "unique(packing_line_id, lot_id)",
            "Each lot can only have one stock quantity snapshot per packing list line.",
        ),
        (
            "account_line_lot_unique",
            "unique(account_line_id, lot_id)",
            "Each lot can only have one stock quantity snapshot per invoice line.",
        ),
        (
            "stock_move_lot_unique",
            "unique(stock_move_id, lot_id)",
            "Each lot can only have one stock quantity snapshot per stock move.",
        ),
    ]

    def _update_if_needed(self, vals):
        self.ensure_one()
        vals_to_write = {}
        for field_name, value in vals.items():
            if field_name in (
                "sale_line_id",
                "packing_line_id",
                "account_line_id",
                "stock_move_id",
                "snapshot_date",
            ):
                continue
            current_value = self[field_name]
            if hasattr(current_value, "id"):
                current_value = current_value.id
            if current_value != value:
                vals_to_write[field_name] = value
        if vals_to_write:
            vals_to_write["snapshot_date"] = vals["snapshot_date"]
            self.write(vals_to_write)

    def get_lot_snapshots(self, model=None, rec_id=None):
        field_by_model = {
            "sale.order.line": "sale_line_id",
            "packing.lists.line": "packing_line_id",
            "account.move.line": "account_line_id",
            "stock.move": "stock_move_id",
        }

        field_name = field_by_model.get(model)

        if not field_name or not rec_id:
            return self.browse()

        return self.search([
            (field_name, "=", rec_id)
        ])