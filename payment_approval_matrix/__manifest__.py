{
    'name': 'Payment Approval Matrix',
    'version': '1.0',
    'category': '',
    'author': "Innovix ERP",
    'summary': '',
    'description': """

    """,
    'depends':  ['mail', 'base', 'account', 'hr_expense', 'payment_request', 'innovix_material_requisition', 'stock_packing_lists', 'stock_return_enhancement', 'multiple_so_single_quotation', 'innovix_branch','innovix_qc'],
    'data': [
        "security/ir.model.access.csv",        
        "views/approval.xml",
        "security/security.xml",
        "views/move.xml",
        "views/expense.xml",
        "views/purchase.xml",
        'views/payment.xml',
        'views/pr.xml',
        'views/mr.xml',
        'views/mi_view.xml',
        'views/adjust.xml',
        # 'views/stock_inventory.xml',
        'views/usage.xml',
        'views/res_partner.xml',
        'views/purchase_request.xml',
        'views/return_so.xml',
        'views/return_po.xml',
        'views/sq.xml',
        'views/stock_picking.xml',
        'views/packing_list.xml',
        "wizard/approval_wizard.xml",
    ],
    'assets': {
        'web.assets_backend': [
            'payment_approval_matrix/static/src/js/*',
            'payment_approval_matrix/static/src/xml/*',
        ],
    },

    'installable': True,
    'auto_install': False,

    'license': 'LGPL-3',
}
