# -*- coding: utf-8 -*-
# Part of Odoo. See LICENSE file for full copyright and licensing details.

{
    'name': 'Innovix Material Usage',
    'version': '1.1',
    'category': '',
    'summary': '',
    'description': """

    """,
    'depends':  ['base', 'stock', 'stock_account', 'account','innvoix_master_data'],
    'data': [
        "security/ir.model.access.csv",
        "security/security.xml",
        'data/ir_sequence_data.xml',
	    'data/usage_data.xml',
        "views/material_usage_view.xml",
        "views/stock_location_view.xml",
        "views/account_journal_view.xml",
        "views/usage_type_view.xml",
    ],
    "license": "LGPL-3",
    'installable': True,
    'auto_install': False
}
