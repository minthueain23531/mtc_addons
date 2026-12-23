# -*- coding: utf-8 -*-
{
    'name': 'MRP Internal',
    'version': '1.1',
    'category': 'MRP',
    'description': """
    This module contains the modification about MRP.
    """,
    'depends':  ['base','mrp','purchase_internal'],
    'data': [
        # 'views/mrp_workcenter_view.xml',
        # 'views/mrp_routing_workcenter_view.xml',
        'views/mrp_bom_view.xml',
    ],
    'installable': True,
    'auto_install': False,
    'license': 'LGPL-3',
}

