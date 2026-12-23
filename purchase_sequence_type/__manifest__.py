# -*- coding: utf-8 -*-
{
    'name': 'Purchase Sequence Type',
    'version': '1.0',
    'summary': 'Purchase Sequence Type',
    'description': '''
        Purchase Sequence Type
    ''',
    'category': 'Uncategorized',
    'author': 'Innovix',
    'depends': ['base', 'purchase'],
    'data': [
        'security/ir.model.access.csv',
        'views/purchase_sequence_type_views.xml',
    ],
    'license': 'LGPL-3',
    'installable': True,
    'application': False,
    'auto_install': False,
}