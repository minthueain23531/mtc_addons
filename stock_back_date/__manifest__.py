# -*- coding: utf-8 -*-
# Part of Odoo. See LICENSE file for full copyright and licensing details.

{
    'name': 'Stock Back Date',
    'version': '18.0.2.2.0',
    'category': 'Inventory/Inventory',
    'author': 'Innovix Solutions',
    'description': """
This module contains the modification about Odoo Stock Management.
    """,
    'depends': [
        'stock',
        'stock_account',
        'mrp_subcontracting_account',
        'innovix_material_usage',
    ],
    'data': [
        'views/picking.xml',
        'views/quant.xml',
        'views/res_config.xml',
    ],
    "license": "LGPL-3",
    'installable': True,
    'auto_install': False
}
