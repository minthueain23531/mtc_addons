# -*- coding: utf-8 -*-
{
    'name': 'Posted Landed Cost Correction',
    'version': '18.0.1.0.0',
    'category': 'Inventory/Inventory',
    'summary': 'Post valuation and COGS corrections from an already posted landed cost.',
    'author': 'Innovix, DevKid',
    'license': 'LGPL-3',
    'depends': ['po_landed_cost'],
    'data': [
        'security/security.xml',
        'security/ir.model.access.csv',
        'data/ir_sequence_data.xml',
        'views/landed_cost_correction_views.xml',
    ],
    'installable': True,
    'application': False,
}