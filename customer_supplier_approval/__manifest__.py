# -*- coding: utf-8 -*-
#############################################################################
#
#    Innovix Solutions. Ltd.
#
#############################################################################
{
    'name': 'Customer/Supplier Approval',
    'version': '18.0.1.0.0',
    'category': 'Extra Tools',
    'summary': """This module allows users to validate or approve contacts """,
    'description': """By this module, you can grant access to users to 
    validate or approve partners. Then you will be able to select only 
    approved partners on sales orders, purchase orders, invoices, bills or 
    delivery orders.""",
    'author': ' Innovix Solutions',
    'company': 'Innovix Solutions',
    'maintainer': 'Innovix Solutions',
    'depends': [ 'contacts', 'stock', 'sale_management', 'account',
                 'purchase', ],
    'data': [
        'security/customer_supplier_approval_groups.xml',
        'security/ir.model.access.csv',
        'views/res_partner_views.xml',
        # 'views/account_move_views.xml',
        'views/customer_approval_request_view.xml',
        # 'views/sale_order_views.xml'
    ],
    'images': ['static/description/banner.jpg'],
    'license': 'AGPL-3',
    'installable': True,
    'auto_install': False,
    'application': False,
}
