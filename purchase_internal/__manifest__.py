# -*- coding: utf-8 -*-

{
    'name': 'Purchase Internal',
    'version': '18.0.1.2.0',
    'category': 'Inventory/Purchase',
    'summary': 'Purchase Orders Internal Customization',
    'description': """
    This module contains the modification about Product orders.
    """,
    'depends': ['base', 'purchase', 'stock', 'account', 'stock_dropshipping', 'purchase_stock', 'innvoix_master_data',
                'product', 'mail', 'product_internal', 'account_internal', 'sale', 'mrp_subcontracting',
                'mrp_subcontracting_purchase', 'stock_account', 'purchase_sequence_type'],
    'data': [
        'security/ir.model.access.csv',
        'security/company_rules.xml',
        'data/sequence.xml',
        'views/base/res_partner_view.xml',
        'views/purchase_request/purchase_request_view.xml',
        'views/purchase_order/purchase_order.xml',
        'views/purchase_order/menu.xml',
        'views/purchase_inquiry/purchase_inquiry_view.xml',
        'views/order_type/order_type_view.xml',
        'views/trade_term/trade_term.xml',
        'views/product/product.xml',
        'views/account/account_journal_view.xml'
    ],
    "license": "LGPL-3",
    'installable': True,
    'auto_install': False
}
