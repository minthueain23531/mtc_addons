{
    'name': 'Customer Complaint Resolution Form',
    'version': '1.0',
    'description': """
This module contains the modification about Odoo Base.
    """,
    'depends':  ['base', 'sale', 'product', 'crm','innvoix_master_data','product_internal','stock_return_enhancement'],
    'data': [
        'data/sequence.xml',
        'security/ir.model.access.csv',
        'views/root_cause_view.xml',
        'views/solution_view.xml',
        'views/complaint_stage_view.xml',
        'views/customer_complaint_view.xml',
        'views/stock_sale_return_view.xml',

    ],
    'sequence': 1,
    'installable': True,
    "license": "LGPL-3",
    'auto_install': False
}
