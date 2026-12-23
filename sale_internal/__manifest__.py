# -*- coding: utf-8 -*-

{
    'name': 'Sale Internal',
    'version': '1.1',
    'category': 'Sale',
    'summary': 'Sale Orders Internal Customization',
    'description': """
    This module contains the modification about Sale orders.
    """,
    'depends':  ['base', 'sale','purchase_internal','documentation_internal', 'sale_stock', 'master_data_carry', 'dialog_wizard'],
    'data': [
        'security/ir.model.access.csv',
        "data/sequence.xml",
        'data/sale_demand_cron.xml',
        'views/base/res_partner_view.xml',
        'views/base/res_config_settings_view.xml',
        'views/order_type/order_type_view.xml',
        'views/sale/sale_order_view.xml',
        'views/sale/sale_order_reason_views.xml',
        'views/sale/menu.xml',
        'views/sale_demand/sale_demand_view.xml',
        # 'views/car_number/car_number.xml',
        # 'views/sale_channel/sale_channel_view.xml',
        'views/shipping_document/shipping_document.xml',
        'views/product/product.xml',
        'views/account/move.xml',
    ],
    'assets': {
        'web.assets_backend': [
            'sale_internal/static/src/xml/sale_product_field.xml',
        ],
    },
    "license": "LGPL-3",
    'installable': True,
    'auto_install': False
}
