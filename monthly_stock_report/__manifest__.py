{
    'name': 'Monthly Stock Report',
    'version': '18.0.1.0.0',
    'category': 'Inventory/Inventory',
    'summary': 'Monthly stock movements and balances by warehouse',
    'license': 'LGPL-3',
    'depends': ['stock', 'web', 'product_internal', 'custom_calculate_document_uom'],
    'external_dependencies': {'python': ['xlsxwriter']},
    'data': [
        'security/ir.model.access.csv',
        'wizard/monthly_stock_report_views.xml',
        'views/monthly_stock_report_preview.xml',
    ],
    'assets': {
        'web.assets_backend': [
            'monthly_stock_report/static/src/month_field.js',
            'monthly_stock_report/static/src/month_field.xml',
        ],
    },
    'installable': True,
}
