# -*- coding: utf-8 -*-

{
    'name': 'CRM Internal',
    'version': '1.1',
    'category': 'CRM/CRM',
    'summary': 'CRM Management',
    'description': """
    This module contains the modification about CRM.
    """,
    'depends':  ['base','crm','customer_supplier_approval'],
    'data': [
        'views/crm_lead_inherit.xml',
        'views/crm_lead_to_opportunity.xml',
        'views/crm_stage.xml',
        'views/partner.xml',
    ],
    "license": "LGPL-3",
    'installable': True,
    'auto_install': False
}
