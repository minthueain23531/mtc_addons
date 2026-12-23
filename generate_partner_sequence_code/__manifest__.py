# -*- coding: utf-8 -*-

{
    'name': 'Generate Partner Sequence Code',
    'version': '1.1',
    'category': 'Partner/Partner',
    'summary': 'Generate Partner Sequence Code',
    'description': """
    This module contains the modification about Partner.
    """,
    'depends':  ['base','account_internal','purchase','purchase_internal'],
    'data': [
        'security/ir.model.access.csv',
        'views/res_partner_view.xml',
        'views/res_partner_type_view.xml',
        # 'views/purchase_order.xml'

    ],
    "license": "LGPL-3",
    'installable': True,
    'auto_install': False
}
