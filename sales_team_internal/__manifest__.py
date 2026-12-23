# -*- coding: utf-8 -*-
#############################################################################

{
    'name': 'Sales Team Internal',
    'version': '0.0.1',
    'category': 'Sales Management',
    'summary': "Sales Management",
    'description': "This module is designed to manage sales",
    'author': 'Innovix',
    'company': 'Innovix',
    'depends': ['base','sales_team','hr', 'sale_internal'],
    'data': [
        'security/ir.model.access.csv',
        'views/crm_team_view.xml',

    ],
    'license': 'AGPL-3',
    'installable': True,
    'auto_install': False,
    'application': False,
}