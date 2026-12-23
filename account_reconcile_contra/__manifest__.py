# -*- coding: utf-8 -*-

{
    'name': 'Account Reconcile Contra',
    'version': '1.0',
    'category': 'Account/Account',
    'summary': 'Account Management',
    'description': """
    This module contains the modification about invoicing and billing.
    """,
    'depends':  ['account_followup', 'account', 'base', 'stock'],
    'data': [
        'security/ir.model.access.csv',
        'views/payment.xml',
        'views/res_config.xml',
        'views/partner.xml',
        'views/move.xml',
        'views/account_journal_view.xml',
        'wizards/contra.xml',
    ],
    "license": "LGPL-3",
    'installable': True,
    'auto_install': False
}
