# -*- coding: utf-8 -*-

{
    'name': 'Packing List BILL',
    'version': '1.1',
    'category': 'Packing Lists Bill/Packing Lists Bill',
    'summary': 'Packing Lists',
    'description': """
    Packing Lists
    """,
    'depends': ['base', 'purchase', 'stock_packing_lists'],
    'data': [
        'security/ir.model.access.csv',
        'wizard/purchase_packing_list_wizard_view.xml',
        'views/packing_list_view.xml',
        'views/purchase_order_view.xml'
    ],
    "license": "LGPL-3",
    'installable': True,
    'auto_install': False
}
