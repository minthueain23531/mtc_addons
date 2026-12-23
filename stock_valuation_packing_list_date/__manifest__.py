{
    'name': 'Stock Valuation Packing List Date',
    'version': '1.0',
    'summary': 'Use Packing List Schedule Date for Inventory Valuation exchange rate',
    'description': """
        This module overrides the exchange rate date for inventory valuation
        for foreign currency transactions to use the Packing List Schedule Date.
        The stock move date and stock JE date remain the same as the Receipt/Picking Schedule Date.
    """,
    'category': 'Inventory/Inventory',
    'author': 'Antigravity',
    'depends': ['stock', 'purchase_stock', 'stock_packing_lists'],
    'data': [],
    'installable': True,
    'application': False,
    'license': 'LGPL-3',
}
