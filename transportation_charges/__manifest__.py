# -*- coding: utf-8 -*-

{
    'name': 'Transportation Charges',
    'version': '1.1',
    'category': 'Packing Lists/Transportation Charges',
    'summary': 'Transportation Charges',
    'description': """
    Transportation Charges
    """,
    'depends':  ['base', 'stock', 'mail', 'quality_control', 'stock_packing_lists'],
    'data': [
        # data
        'data/sequence.xml',
        # security
        'security/ir.model.access.csv',
        # view
        'views/transportation_charges_view.xml',
    ],
    "license": "LGPL-3",
    'installable': True,
    'auto_install': False
}
