{
    'name': 'Temporary Account Report Filter',
    'version': '18.0.1.0.0',
    'category': 'Accounting/Accounting',
    'summary': 'Add a multi-account filter to the unrealized currency report',
    'author': 'Innovix',
    'license': 'AGPL-3',
    'depends': [
        'account_reports_custom',
        'account_report_internal',
    ],
    'assets': {
        'web.assets_backend': [
            'tmp_account_report_filter/static/src/components/'
            'multicurrency_revaluation_report/account_filter.xml',
            'tmp_account_report_filter/static/src/components/'
            'multicurrency_revaluation_report/account_filter.scss',
        ],
    },
    'installable': True,
    'auto_install': False,
}
