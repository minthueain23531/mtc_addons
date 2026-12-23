{
    'name': 'Order Tempo',
    'version': '1.0',
    'summary': 'Temporary storage of shipping data linked with delivery and receipt',
    'description': """
Order Tempo Module
==================
This module stores temporary shipping data, separated as delivery and receipt,
with product line details.
""",
    'author': 'Innovix Solutions',
    'category': 'Warehouse',
    'depends': ['base', 'stock', 'sale', 'purchase', 'stock_packing_lists', 'mail'],
    'data': [
        'security/ir.model.access.csv',
        'data/sequence.xml',
        'views/order_tempo_views.xml',
    ],
    "license": "LGPL-3",
    'installable': True,
    'application': True,
}
