# -*- coding: utf-8 -*-
# Part of Odoo. See LICENSE file for full copyright and licensing details.

{
    'name': 'Stock Account Internal',
    'version': '1.0',
    'description': """
This module contains the modification about Odoo Base.
    """,
    'depends':  ['stock_account', 'account', 'generate_partner_sequence_code'],
    'data': [
        'views/product_category.xml',
        'security/ir.model.access.csv',
    ],
    "license": "LGPL-3",
    'installable': True,
    'auto_install': False
}
