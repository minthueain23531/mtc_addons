# -*- coding: utf-8 -*-
# Part of Odoo. See LICENSE file for full copyright and licensing details.

{
    'name': 'Account Internal',
    'version': '1.5',
    'description': """
This module contains the modification about Accounting.
    """,
    'depends':  ['base', 'account', 'account_followup','product_internal', 'master_data_carry','analytic'],
    'data': [
        'security/ir.model.access.csv',
        'views/account_move_views.xml',
        'views/invoice_method.xml',
        'views/account_payment_view.xml',
        'views/menu.xml',
        'views/move.xml',
        'views/account_journal.xml',
        'views/account_asset_view.xml',
        'views/account_analytic_account_views.xml',
        'wizards/account_payment_register.xml',

    ],
    "license": "LGPL-3",
    'installable': True,
    'auto_install': False
}
