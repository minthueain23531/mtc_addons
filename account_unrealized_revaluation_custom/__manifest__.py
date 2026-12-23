{
    'name': 'Unrealized Currency Revaluation Custom Entries',
    'version': '18.0.1.1.0',
    'category': 'Accounting/Accounting',
    'summary': 'Create and track custom unrealized currency revaluation entries',
    'author': 'Innovix',
    'license': 'AGPL-3',
    'depends': ['account_reports'],
    'data': [
        'views/res_config_settings_views.xml',
        'views/multicurrency_revaluation_wizard_views.xml',
        'views/account_move_views.xml',
    ],
    'installable': True,
    'auto_install': False,
}
