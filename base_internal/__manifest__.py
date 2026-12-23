# -*- coding: utf-8 -*-

{
    'name': 'Base Internal',
    'version': '1.1',
    'category': 'Partner/Partner',
    'summary': 'Partner Management',
    'description': """
    This module contains the modification about Partner.
    """,
    'depends':  ['base','account','innvoix_master_data','customer_supplier_approval'],
    'data': [
        'views/base_internal_view.xml',
        'views/ir_actions_report.xml',

    ],
    "license": "LGPL-3",
    'installable': True,
    'auto_install': False
}
