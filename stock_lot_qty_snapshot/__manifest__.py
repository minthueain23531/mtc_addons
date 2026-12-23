# -*- coding: utf-8 -*-
{
    "name": "Stock Lot Quantity Snapshot",
    "summary": "Save selected lot stock quantities on sale order lines",
    "version": "18.0.1.0.0",
    "author": "Innovix",
    "category": "Warehouse",
    "license": "LGPL-3",
    "depends": [
        "sale_stock",
        "stock_packing_lists",
        "account_move_create_picking",
        "sale_shipping_lot",
    ],
    "data": [
        "security/ir.model.access.csv",
        "views/stock_lot_qty_snapshot_views.xml",
        "views/sale_order_views.xml",
        "views/packing_lists_views.xml",
        "views/account_move_views.xml",
        "views/stock_picking_views.xml",
    ],
    "post_init_hook": "post_init_hook",
    "installable": True,
    "application": False,
    "auto_install": False,
}
