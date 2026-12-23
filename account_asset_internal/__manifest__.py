# -*- coding: utf-8 -*-

{
    'name': 'Account Asset',
    'version': '1.1',
    'description': """
This module contains the modification about Accounting.
    """,
    'depends': ['account', 'account_asset'],
    'data': [
        'security/ir.model.access.csv',
        'views/account_asset.xml',
        'views/asset_modify_views.xml',
    ],
    'license': 'LGPL-3',
    'installable': True,
    'auto_install': False,
}
