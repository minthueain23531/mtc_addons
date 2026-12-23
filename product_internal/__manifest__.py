# -*- coding: utf-8 -*-

{
    'name': 'Product Internal',
    'version': '1.1',
    'category': 'Product',
    'summary': 'Product Management',
    'description': """
    This module contains the modification about Product orders.
    """,
    'depends':  ['base', 'product','innvoix_master_data','stock','stock_delivery','account',],
    'data': [
        'views/product_template_view.xml',
        'views/product_category_view.xml',
        'views/product_supplierinfo_view.xml',
    ],
    "license": "LGPL-3",
    'installable': True,
    'auto_install': False
}
