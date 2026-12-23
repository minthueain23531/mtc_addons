# -*- coding: utf-8 -*-
#############################################################################

{
    'name': 'Account Reports',
    'version': '0.0.1',
    'category': 'Account Management',
    'summary': "Account Management",
    'description': "This module is designed to manage account",
    'author': 'Innovix',
    'company': 'Innovix',
    'depends': ['account_reports'],
    'data': [
        'views/account_report_view.xml'
    ],
    'assets': {
        'web.assets_backend': [
            'account_report_internal/static/src/xml/filters.xml',
            'account_report_internal/static/src/xml/filter_template.xml',
        ],
    },
    'license': 'AGPL-3',
    'installable': True,
    'auto_install': False,
    'application': False,
}
