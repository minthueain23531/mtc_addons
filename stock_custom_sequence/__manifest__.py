# -*- coding: utf-8 -*-
# Part of Odoo. See LICENSE file for full copyright and licensing details.

{
    'name': 'Stock Custom Sequence',
    'version': '1.0',
    'description': """
This module contains the modification for stock custom sequence.
    """,
    'depends':  ['base', 'stock', 'custom_prefix_suffix_sequence'],
    'data': [
        'data/sequence.xml',
        'views/stock_picking_type_view.xml'
    ],
    "license": "LGPL-3",
    'installable': True,
    'auto_install': False
}
