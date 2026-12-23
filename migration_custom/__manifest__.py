{
    "name": "Migration Custom",
    "summary": "Migrate new fields value for exiting records.",
    "version": "18.0.1.1.0",
    "depends": [
        "purchase_internal",
        "stock_packing_lists",
        "innovix_purchase_supplier_comparison",
    ],
    "post_init_hook": "post_init_hook",
    "installable": True,
    "application": False,
    "license": "LGPL-3",
}