{
    "name": "Innvoix Material Requisition",
    "version": "1.0",
    "description": """
This module contains the modification about Odoo Base.
    """,
    "depends": [
        "base",
        "sale",
        "product",
        "web",
        "report_controller",
        "hr",
        "innvoix_master_data",
        "product_internal",
        "purchase_internal",
        "mrp",
        "innovix_material_usage",
        "v18_view_nodes",
        "sale_internal"
    ],
    "data": [
        "security/ir.model.access.csv",
        "security/ir_rules.xml",
        "views/root.xml",
        "views/view.xml",
        "views/request.xml",
        "data/sequence.xml",
        "views/material_usage.xml",
        "views/material_inquiry.xml",
        "views/request_type.xml",
        "views/purchase.xml",
        "views/picking.xml",
        "views/mr_request_compare_report_view.xml",
        "wizards/mr_request_compare_report.xml",
    ],
    "sequence": 1,
    "license": "LGPL-3",
    "installable": True,
    'auto_install': False
}
