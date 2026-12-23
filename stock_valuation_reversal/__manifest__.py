{
    "name": "Stock Valuation Reversal",
    "summary": "AVCO source-cost reversals and current-cost customer returns",
    "description": """
AVCO reversals use source valuation; ordinary AVCO customer returns use current
average cost. Standard and FIFO retain Odoo default valuation.
    """,
    "version": "18.0.1.5.0",
    "category": "Inventory/Inventory",
    "author": "Innovix Solutions",
    "license": "LGPL-3",
    "depends": ["stock_account", "purchase_stock", "sale_stock", "stock_packing_list_bill"],
    "data": [
        "wizard/stock_return_picking_views.xml",
        "views/stock_picking_views.xml",
        "views/stock_valuation_layer_views.xml",
    ],
    "installable": True,
    "application": False,
    "auto_install": False,
}
