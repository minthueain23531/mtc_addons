# -*- coding: utf-8 -*-
{
    "name": "Account Report Custom",
    "summary": "To Modify Accounting Report",
    "version": '1.19',
    "author": "Innovix",
    "category": "Accounting/Report",
    "license": "AGPL-3",
    "complexity": "normal",
    "website": "",
    "depends": ["account", "account_reports", "account_report_internal", "purchase_stock", "stock_landed_costs"],
    "data": [
        "data/multicurrency_revaluation_report.xml",
        "data/cashflow_indirect_report.xml",
        "data/statement_of_changes_equity.xml",
        "data/gross_profit_report.xml",
        "data/general_ledger_columns.xml",
        "view/external_value.xml",
        "view/account_report.xml",
        "view/report_menu.xml",
    ],
    "assets": {
        "web.assets_backend": [
            "account_reports_custom/static/src/components/gross_profit/filters.js",
            "account_reports_custom/static/src/components/gross_profit/filters.xml",
            "account_reports_custom/static/src/components/gross_profit/filters.scss",
            "account_reports_custom/static/src/components/multicurrency_revaluation_report/account_filter.xml",
            "account_reports_custom/static/src/components/multicurrency_revaluation_report/account_filter.scss",
        ],
    },
    "auto_install": False,
    "installable": True,
}
