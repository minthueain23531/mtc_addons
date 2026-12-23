{
    'name': 'Innvoix Master Form',
    'version': '1.0',
    'description': """
This module contains the modification about Odoo Base.
    """,
    'depends':  ['base', 'sale', 'product', 'analytic', 'account', 'purchase', 'stock', 'mail','hr','innovix_approver'],
    'data': [
        'security/ir.model.access.csv',
        'views/product/product.xml',
        'views/menu/menu.xml',
        'views/purchase/payment_category.xml',
        'views/base/supplier_type.xml',
        'views/approval_matrix/matrix.xml',
        'views/nrc/nrc.xml',
    ],
    'sequence': 1,
    "license": "LGPL-3",
    'installable': True,
    'auto_install': False

}
