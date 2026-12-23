# -*- coding: utf-8 -*-

{
    'name': 'Sales Target',
    'version': '1.1',
    'category': 'Sales',
    'summary': 'Manage Sales Targets for Sales Teams',
    'description': """
    'A module to set and track sales targets for sales teams and individuals.',
    """,
    'depends': ['base', 'sale', 'crm', 'sale_internal', 'stock_packing_lists', 'account_accountant'],
    'data': [
        'security/ir.model.access.csv',
        'views/sale_target_view.xml',
        'views/sale_target_generate_view.xml',
        'views/sale_target_menu.xml',
        'wizards/sale_target_report_view.xml',
    ],
    "license": "LGPL-3",
    'installable': True,
    'auto_install': False
}
