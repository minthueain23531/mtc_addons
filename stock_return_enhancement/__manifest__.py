{
    'name': 'Stock Return Enhancement',
    'version': '1.1',
    'depends': ['account', 'stock', 'sale', 'purchase', 'purchase_internal','purchase_sequence_type'],
    'data': [
        'security/ir.model.access.csv',
        'security/company_rules.xml',
        'data/stock_return_sequence.xml',
        'views/stock_return_menu.xml',
        'views/stock_return_view.xml',
        'views/stock_sale_return.xml',
    ],
    "license": "LGPL-3",
    'installable': True,
    'auto_install': False
}