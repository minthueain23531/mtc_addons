import logging
from odoo import api, fields, models, _


class ResConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'

    discount_sale_product_categ_id = fields.Many2one(string='Default Discount Sale Product Category',
                                                     related='company_id.discount_sale_product_categ_id',
                                                    readonly=False)
    discount_purchase_product_categ_id = fields.Many2one(string='Default Discount Purchase Product Category',
                                                     related='company_id.discount_purchase_product_categ_id',
                                                     readonly=False)