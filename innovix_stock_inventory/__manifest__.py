# -*- coding: utf-8 -*-
# Part of Odoo. See LICENSE file for full copyright and licensing details.

{
    'name': 'Stock Adjustment',
    'version': '18.0.1.1.0',
    'description': """
This module contains the modification about Odoo Stock Management.
    """,
    'depends': ['mail', 'stock', 'stock_account'],
    'data': [
        'data/sequence.xml',
        'security/stock_inventory_security.xml',
        'security/ir.model.access.csv',
        'views/adjust.xml',
        'views/product.xml',
    ],
    "license": "LGPL-3",
    'installable': True,
    'auto_install': False
}
