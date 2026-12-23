# -*- coding: utf-8 -*-

{
    'name': 'Packing Lists',
    'version': '1.1',
    'category': 'Packing Lists/Packing Lists',
    'summary': 'Packing Lists',
    'description': """
    Packing Lists
    """,
    'depends': ['base', 'sale_management', 'stock', 'sale', 'purchase', 'sale_stock', 'purchase_stock', 'mail',
                'sale_internal', 'stock_internal', 'purchase_internal','quality_control',],
    'data': [
        # data
        'data/sequence.xml',
        # security
        'security/ir.model.access.csv',
        'security/company_rules.xml',
        'wizards/packing_list_backorder_confirmation.xml',
        # view
        'views/packing_lists_view.xml',
        'views/purchase_order_view.xml',
        'views/stock_picking.xml',
        'views/sale_order_view.xml',
        'views/product_template_view.xml',
        'views/res_config_settings.xml',
        'views/stock_return_picking_view.xml',
        'views/uom_category_view.xml',
        # 'views/stock_picking_type.xml',
    ],
    'assets': {
        'web.assets_backend': [
            'stock_packing_lists/static/src/js/packing_product_description_field.js',
        ],
    },
    "images": ["static/description/icon.png"],
    "license": "LGPL-3",
    'installable': True,
    'auto_install': False
}
