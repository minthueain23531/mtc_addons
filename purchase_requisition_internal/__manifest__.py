# -*- coding: utf-8 -*-
{
    'name': 'Purchase Requisition Internal',
    'version': '1.0',
    'summary': 'Extends Purchase Requisition for internal use',
    'sequence': 10,
    'description': """
        This module extends the Purchase Requisition module in Odoo 18 to include internal requisition features.
    """,
    'category': 'Purchases',
    'author': 'Innovix Solutions',
    'website': 'https://yourwebsite.com',
    'license': 'LGPL-3',
    'depends': ['purchase_requisition', 'customer_supplier_approval', 'purchase_internal','innovix_purchase_supplier_comparison','po_landed_cost','custom_calculate_document_uom'],
    'data': [
        'views/purchase_requisition_internal_views.xml',
    ],
    'installable': True,
    'application': False,
    'auto_install': False,
}