{
    'name': "Document ISO Number",
    'version': '18.0',
    'category': 'Tools',
    'summary': "Show ISO Number in Reports Footer",
    'author': "Innovix",
    'depends': ['base', 'sale'],
    'data': [
        'security/ir.model.access.csv',
        'views/iso_document_views.xml',
        'reports/report_templates.xml',
    ],
    'license': 'AGPL-3',
    'installable': True,
    'auto_install': False,
    'application': False,
}
