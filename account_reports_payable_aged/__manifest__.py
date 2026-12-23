# -*- coding: utf-8 -*-
{
    "name": "Payable Aged",
    "summary": "Partner-wise payable ageing report",
    "version": "18.0.1.0.0",
    "category": "Accounting/Reporting",
    "license": "AGPL-3",
    "depends": ["account", "account_reports", "account_reconcile_contra"],
    "data": [
        "data/payable_aged_report.xml",
        "views/report_menu.xml",
        "views/payable_aged_pdf.xml",
    ],
    "assets": {
        "web.assets_backend": [
            "account_reports_payable_aged/static/src/components/payable_aged/filters.js",
            "account_reports_payable_aged/static/src/components/payable_aged/filters.xml",
        ],
    },
    "installable": True,
    "application": False,
}
