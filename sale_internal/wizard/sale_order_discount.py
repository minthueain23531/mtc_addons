from odoo import Command, _, api, fields, models


class SaleOrderDiscount(models.TransientModel):
    _inherit = 'sale.order.discount'

    def _prepare_discount_product_values(self):
        res = super()._prepare_discount_product_values()
        res['categ_id'] = self.company_id.discount_sale_product_categ_id.id
        return res