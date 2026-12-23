{
    'name': 'Plan Production',
    'category': 'MRP Plan Production',
    'summary': 'Plan Production',
    'description': """
        Plan Production
    """,
    'depends':  ["base", "mrp"],
    'data': [
        # security
        'security/ir.model.access.csv',
        # views
        'views/plan_production_year_view.xml',
        'views/plan_production_view.xml',
        # wizard views
        'wizards/plan_sale_actual_production_report_view.xml'
    ],
    "license": "LGPL-3",
    'installable': True,
    'auto_install': False
}
