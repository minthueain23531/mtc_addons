{
    "name": "Allow UOM Control",
    "version": "1.0",
    "author": "Innovix Solutions",
    "depends": ["stock", "uom", "product", "purchase", "sale", "innovix_material_requisition", "innovix_stock_inventory", "stock_return_enhancement"],
    "data": [
        "security/ir.model.access.csv",
        "views/product.xml",
        "views/stock_quant.xml",
        "views/stock_inventory.xml",
        "wizard/generate_uom.xml",
        "views/allow_uom_view.xml",
        "views/product_category.xml",
        "views/uom_category_view.xml",
        "views/stock_sale_return.xml",
    ],
    "license": "LGPL-3"
}
