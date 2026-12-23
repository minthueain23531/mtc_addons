{
    "name": "Account Outstanding Partial Reconcile",
    "version": "18.0.1.0.0",
    "summary": "Choose a partial amount when assigning outstanding credits or debits.",
    "category": "Accounting/Accounting",
    "depends": ["account"],
    "data": [
        "security/ir.model.access.csv",
        "views/account_outstanding_partial_reconcile_wizard_views.xml",
    ],
    "assets": {
        "web.assets_backend": [
            "account_outstanding_partial_reconcile/static/src/js/account_payment_field_patch.js",
        ],
    },
    "installable": True,
    "application": False,
    "license": "LGPL-3",
}
