# -*- coding: utf-8 -*-
# Part of Odoo. See LICENSE file for full copyright and licensing details.

{
    'name': 'Stock Internal',
    'version': '1.0',
    'description': """
This module contains the modification about Odoo Base.
    """,
    'depends':  ['base','mail', 'account', 'sale', 'stock', 'stock_landed_costs', 'purchase_internal', 'po_landed_cost', 'documents'],
    'data': [
        'security/ir.model.access.csv',
        'data/user_access.xml',
        'wizards/stock_move_import_wizard.xml',
        'wizards/internal_transfer_operation_type_warning_wizard.xml',
        'views/stock_picking.xml',
        'views/stock_backorder.xml',
        'views/account_move_view.xml',
        'views/stock_move.xml',
        'views/quant.xml',
        'views/picking_type.xml',
        'views/documents.xml',
        'views/lot.xml',
        'views/stock_valuation_layer.xml',
        'views/product_views.xml',
    ],
    "license": "LGPL-3",
    'installable': True,
    'auto_install': False
}
