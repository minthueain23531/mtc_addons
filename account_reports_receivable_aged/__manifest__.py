# -*- coding: utf-8 -*-
{
    "name": "Receivable Aged",
    "summary": "Partner-wise receivable ageing report",
    "version": "18.0.1.0.0",
    "category": "Accounting/Reporting",
    "license": "AGPL-3",
    "depends": ["account", "account_reports", "account_reconcile_contra"],
    "data": [
        "data/receivable_aged_report.xml",
        "views/report_menu.xml",
        "views/receivable_aged_pdf.xml",
    ],
    "assets": {
        "web.assets_backend": [
            "account_reports_receivable_aged/static/src/components/receivable_aged/filters.js",
            "account_reports_receivable_aged/static/src/components/receivable_aged/filters.xml",
        ],
    },
    "installable": True,
    "application": False,
}
