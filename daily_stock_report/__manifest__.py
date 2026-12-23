{
    'name': 'Daily Stock Reports',
    'version': '1.0',
    'category': 'Inventory',
    'summary': 'Report showing Daily Stock In/Out',
    'description': 'A wizard to generate a report of Daily Stock In/Out.',
    'author': 'INnovix Solutions',
    'website': 'http://www.innovix.com',
    'depends': ['stock'],
    'data': [
        'security/ir.model.access.csv',
        'views/daily_stock_report_wizard_view.xml',
        'views/daily_stock_report_preview.xml',
    ],
    "license": "LGPL-3",
    'installable': True,
    'application': False,
}
