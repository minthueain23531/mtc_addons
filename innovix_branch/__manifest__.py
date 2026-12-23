# -*- coding: utf-8 -*-

{
    'name': 'Innovix Branch',
    'version': '1.1',
    'category': 'Partner/Partner',
    'summary': 'Branch',
    'description': """
                       This module contains the modification about Partner.
                       """,
    'depends': ['base', 'account', 'sale', 'purchase', 'purchase_internal', 'innovix_purchase_supplier_comparison',
                'stock_packing_lists', 'stock_account', 'payment_request', 'stock_return_enhancement',
                'custom_calculate_document_uom'],
    'data': [
        'security/ir.model.access.csv',
        'security/res_branch_rules.xml',
        'views/res_branch_view.xml',
        'views/sale_order_view.xml',
        'views/account_move_view.xml',
        'views/account_payment_register.xml',
        'views/purchase_order_view.xml',
        'views/purchase_request.xml',
        'views/purchase_requisition.xml',
        'views/packing_lists.xml',
        'views/stock_picking.xml',
        'views/stock_valuation_layer.xml',
        'views/payment_request_view.xml',
        'views/hr_expense_view.xml',
        'views/hr_expense_sheet_view.xml',
        'views/material_requisition.xml',
        'views/stock_return_view.xml',
        'views/stock_sale_return_view.xml',
        'views/material_usage_view.xml'
    ],
    "license": "LGPL-3",
    'installable': True,
    'auto_install': False
}
