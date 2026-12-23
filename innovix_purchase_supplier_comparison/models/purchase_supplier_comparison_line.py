from odoo import api, fields, models, _
from odoo.exceptions import UserError
from lxml import etree


class PurchaseSupplierComparison(models.Model):
    _name = 'purchase.supplier.comparison.line'
    _description = 'PurchaseSupplierComparisonLine'

    supplier_comparison_id = fields.Many2one('purchase.supplier.comparison')
    product_id = fields.Many2one('product.product')
    product_code = fields.Char(string="Stock Code", store=True)
    qty = fields.Float(string='Quantity')
    unit_price = fields.Float(string='Unit Price')
    purchase_requisition_id = fields.Many2one('purchase.requisition', string='Purchase Requisition',
                                              required=False, store=True)
    purchase_request_ids = fields.Many2many('purchase.request', string='Purchase Requests', store=True)

