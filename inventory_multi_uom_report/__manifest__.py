# Copyright 2019 Ecosoft Co., Ltd. (http://ecosoft.co.th)
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).

{
    "name": "Inventory Multi UOM Report",
    "summary": "Multi UOM Inventory Reporting.",
    "version": "16.0.0",
    "category": "Warehouse",
    "website": "https://github.com/OCA/stock-logistics-reporting",
    "author": "Ecosoft, Odoo Community Association (OCA)",
    "license": "AGPL-3",
    "depends": ["stock", "product_internal", "date_range", "report_xlsx_helper"],
    "data": [
        "security/ir.model.access.csv",
        "data/paper_format.xml",
        "data/report_data.xml",
        "wizard/inventory_multi_uom_report_wizard_view.xml",
        "wizard/inventory_multi_uom_report_preview.xml",
    ],
    "installable": True,
}
