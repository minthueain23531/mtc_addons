# -*- coding: utf-8 -*-
{
    "name": "Disable Quick Create",
    "version": "1.0",
    "summary": "Disable all Create / Create & Edit / Quick Create buttons for Many2One and Many2Many fields",
    "category": "Custom",
    'author': 'Innovix Solutions',
    "depends": ["web"],
    "assets": {
        "web.assets_backend": [
            "disable_quick_create/static/src/js/disable_relational_create.js",
        ],
    },
    "installable": True,
    "application": False,
    "auto_install": False,
    "images": ["static/description/icon.png"],
    'license': 'LGPL-3',
}
