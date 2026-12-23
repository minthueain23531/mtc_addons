# -*- coding: utf-8 -*-
# Part of Odoo. See LICENSE file for full copyright and licensing details.

{
    'name': 'Account Custom Currency Rate',
    'version': '1.0',
    'description': """
This module contains the modification about Accounting.
    """,
    'depends':  ['account', 'base', 'sale'],
    'data': [
        'views/move.xml',
        'views/payment.xml',
        'views/sale.xml',
        'wizards/account_payment_register.xml'
    ],
    "license": "LGPL-3",
    'installable': True,
    'auto_install': False
}
