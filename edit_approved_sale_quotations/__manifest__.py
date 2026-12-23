{
    'name': 'Edit Approved Sales Quotations',
    'version': '1.0',
    'author': "Innovix Solutions",
    'summary': 'Allow authorized users to edit approved sales quotations before sales order creation',
    'description': """
        This module allows users with the designated access group
        to edit approved sales quotations before they are converted
        into sales orders.

        Other users cannot edit approved quotations.
        Once a sales order is created or confirmed, the quotation
        becomes readonly.
    """,
    'depends':  ['base', 'sale','sale_internal','innovix_branch','stock_reserve','payment_approval_matrix'],
    'data': [
        "security/security.xml",
        "views/sale_order_view.xml",
    ],

    'installable': True,
    'auto_install': False,
    'license': 'LGPL-3',
}
