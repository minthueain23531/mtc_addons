{
    'name': 'V18E Account Reports Custom',
    'version': '18.0.1.0.0',
    'category': 'Accounting/Accounting',
    'summary': 'Use auditable as-of-date rates for unrealized currency revaluation',
    'author': 'Innovix',
    'license': 'AGPL-3',
    'depends': [
        'account_reports_custom',
        'account_report_internal',
    ],
    'assets': {
        'web.assets_backend': [
            'v18e_account_reports_custom/static/src/components/'
            'multicurrency_revaluation_report/exchange_rate.xml',
            'v18e_account_reports_custom/static/src/components/'
            'multicurrency_revaluation_report/exchange_rate.scss',
        ],
    },
    'installable': True,
    'auto_install': False,
}
