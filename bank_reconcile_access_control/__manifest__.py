# -*- coding: utf-8 -*-

{
    'name': 'Bank Reconciliation Access Control',
    'version': '18.0.1.0.0',
    'category': 'Accounting/Accounting',
    'summary': 'Restrict Bank Transaction edits after creation',
    'depends': ['bank_reconcile_internal'],
    'assets': {
        'web.assets_backend': [
            'bank_reconcile_access_control/static/src/xml/bank_rec_form.xml',
        ],
    },
    'license': 'LGPL-3',
    'installable': True,
    'auto_install': False,
}
