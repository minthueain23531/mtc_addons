{
    "name": "Purchase Supplier Comparison",
    "author": "Agga, Innovix Solutions",
    "depends": ["base", "web", "mail", "purchase_internal", "purchase_requisition", "innvoix_master_data",
                'innovix_material_requisition','account_internal','purchase_sequence_type'],
    "data": [
        "security/ir.model.access.csv",
        "security/company_rules.xml",
        "data/ir_sequence.xml",
        "views/purchase_supplier_comparison.xml",
        "views/purchase_requisition_form.xml",
        "views/purchase_request.xml",
        "views/menus.xml",
        "views/purchase_order.xml",
        "reports/comparison_print.xml",
        "reports/psc_layout.xml",
    ],
    "assets": {
        "web.assets_backend": [
            "innovix_purchase_supplier_comparison/static/src/comparison_view/**/*",
        ],
    },
    "license": "LGPL-3"
}
