from odoo import api, fields, models


class ResConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'

    purchase_discount_product_id = fields.Many2one('product.product', 'Purchase Discount Product', related='company_id.purchase_discount_product_id', readonly=False)
