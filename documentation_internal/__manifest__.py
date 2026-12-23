# -*- coding: utf-8 -*-

{
    'name': 'Documentation Internal',
    'version': '1.1',
    'category': 'Partner/Partner',
    'summary': 'Partner Management',
    'description': """
    This module contains the modification about Partner.
    """,
    'depends':  ['documents','mail',],
    'data': [
        'security/ir.model.access.csv',
        'data/sequence.xml',
        'views/shipping_document_view.xml',


    ],
    "license": "LGPL-3",
    'installable': True,
    'auto_install': False
}
