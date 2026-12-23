# -*- coding: utf-8 -*-
# Part of Odoo. See LICENSE file for full copyright and licensing details.

{
    'name': 'Payment Request',
    'version': '1.0',
    'description': """
This module contains the modification about Odoo HR Management.
    """,
    'depends':  ['hr', 'account', 'innvoix_master_data', 'account_reconcile_contra','purchase_internal'],
    'data': [
        'security/ir.model.access.csv',
        'security/ir_rules.xml',
        'views/root.xml',
        'views/request.xml',
        'views/expense.xml',
        'data/sequence.xml',
        'views/account_payment.xml',
        'wizard/account_payment_register.xml',
        'wizard/payment_request_line_wizard.xml',

    ],
    "license": "LGPL-3",
    'installable': True,
    'auto_install': False
}
