{
    "name": "Custom Calculate Document UOM",
    "version": "18.0.1.1.0",
    "author": "Innovix Solutions",
    "depends": ["base", "sale", "product_internal", "purchase_internal", "stock_packing_lists", "stock_internal",
                "stock_return_enhancement", "innovix_material_requisition", "allow_uom_control",
                "multi_shipping_single_so", 'mrp', "innovix_material_usage", "crm_customer_complaint_resolution", "stock_account"],
    "data": [
        "security/ir.model.access.csv",
        'views/sale_order_view.xml',
        'views/sale_return.xml',
        'views/purchase.xml',
        'views/stock_return.xml',
        'views/material_inquiry_view.xml',
        'views/material_requisition_view.xml',
        'views/packing_list.xml',
        'views/stock_move.xml',
        'views/purchase_requisition_view.xml',
        'views/purchase_request_view.xml',
        "views/product.xml",
        "views/product_category.xml",
        "views/mrp_bom_view.xml",
        "views/account_move_view.xml",
        "views/material_usage_view.xml",
        "views/customer_complaint_view.xml",
        "views/stock_move_line_view.xml",
        "views/stock_valuation_layer.xml"
    ],
    "assets": {
        "web.assets_backend": [
            "custom_calculate_document_uom/static/src/css/style.css",
        ],
    },
    "license": "LGPL-3"
}
