# -*- coding: utf-8 -*-

{
    'name': 'Bank Reconciliation Internal',
    'version': '1.6',
    'description': """
This module contains the modification about Bank Reconciliation.
    """,
    'depends': ['account', 'account_accountant'],
    'data': [
        'views/account_bank_statement.xml',
    ],
    'assets': {
        'web.assets_backend': [
            'bank_reconcile_internal/static/src/xml/bank_rec_form.xml',
        ],
    },
    'license': 'LGPL-3',
    'installable': True,
    'auto_install': False,
}
