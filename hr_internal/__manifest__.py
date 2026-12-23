# -*- coding: utf-8 -*-
# Part of Odoo. See LICENSE file for full copyright and licensing details.

{
    'name': 'HR Internal',
    'version': '1.0',
    'description': """
This module contains the modification about Odoo HR Management.
    """,
    'depends': ['hr', 'analytic'],
    'data': [
        'security/hr_security.xml',
        'views/hr.xml',
    ],
    "license": "LGPL-3",
    'installable': True,
    'auto_install': False
}
