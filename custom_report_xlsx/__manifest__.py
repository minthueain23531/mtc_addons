# -*- coding:utf-8 -*-

{
    'name': 'Custom Detail Report',

    'category': 'Reporting',

    'sequence': 39,

    'summary': 'Custom report',

    'description': "",

    'depends': ['base', 'stock', 'web', 'sale', 'purchase', 'report_controller', 'mrp', 'stock_packing_lists','report_approver_level','master_data_carry','innovix_branch'],

    'data': [
        'security/ir.model.access.csv',
        'wizards/delivery_order_report.xml',
        'wizards/good_receipt_report.xml',
        'wizards/internal_transfer_report.xml',
        'wizards/material_usage_report.xml',
        'wizards/mrp_order_report.xml',
        'wizards/sale_detail_report.xml',
        'wizards/purchase_detail_report.xml',
        'views/purchase_detail_report_view.xml',
        'wizards/sale_analysis_detail_report_wizard.xml',
        'views/sale_analysis_report_preview.xml',
        'wizards/sale_order_balance_report.xml',
        'wizards/sale_order_report_view.xml',
        'wizards/billing_lists_view.xml',
        'wizards/sale_register_report_view.xml',
        "report/billing_lists_preview_template.xml",
        "report/paper_format.xml",
        'report/report_data.xml',
        'views/sale_order_balance_report_preview.xml',
        'views/sale_order_report_preview.xml',
        'views/delivery_order_report_preview.xml',
        'views/material_usage_report_view.xml',
        'views/good_receipt_report_preview.xml',
        'views/internal_transfer_report.xml',
        'views/sale_detail_report_preview.xml',
        'views/sale_registry_report_invoice_preview.xml',
        'views/purchase_return_report.xml',
        'wizards/purchase_return_report.xml',
        'wizards/ground_stock_adjustment_report.xml',
        'views/ground_stock_adjustment_report_preview.xml',
        'wizards/physical_adjustment_report.xml',
        'views/physical_adjustment_report_preview.xml',
        'wizards/sale_order_balance_report_inventory.xml',
        'views/sale_order_balance_report_inventory_preview.xml',

    ],
    "assets": {
        "web.assets_backend": [
            "custom_report_xlsx/static/src/js/billing_list.js",
            "custom_report_xlsx/static/src/xml/billing_list.xml",
            "custom_report_xlsx/static/src/css/billing_list.css",
        ]
    },

    'installable': True,
    "license": "LGPL-3",
    'application': False,

}
