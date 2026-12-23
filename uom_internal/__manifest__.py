{
    "name": "Innovix UoM Internal Update",
    "version": "18.0.1.0.0",
    "summary": "Update UoM Categories and Units in Odoo 18",
    "description": """
        This module updates and standardizes Units of Measure (UoM) and UoM Categories
        for consistent product handling across Sales, Purchase, Inventory, and Manufacturing.
    """,
    "author": "Innovix",
    "category": "Inventory",
    "license": "LGPL-3",
    "depends": ["stock", "uom"],
    "data": [
        "views/uom_uom_views.xml",
        "data/category.xml",
    ],
    "installable": True,
    "application": False,
    "auto_install": False,
}
