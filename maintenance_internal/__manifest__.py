# -*- coding: utf-8 -*-
#############################################################################

{
    'name': 'Maintenance Internal',
    'version': '0.0.1',
    'category': 'Maintenance',
    'summary': "Manage internal maintenance requests.",
    'description': "This module is designed to manage account",
    'author': 'Innovix',
    'company': 'Innovix',
    'depends': ['base', 'maintenance', 'hr'],
    'data': [
        'security/ir.model.access.csv',
        'views/maintenance_request_view.xml',
        'views/maintenance_equipment_view.xml',
        'views/brand_model_view.xml',
        'views/measurement_type.xml',
    ],
    'license': 'AGPL-3',
    'installable': True,
    'auto_install': False,
    'application': False,
}
