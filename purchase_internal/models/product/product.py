from odoo import models, fields, api, _
import re
from odoo.exceptions import ValidationError,UserError

class ProductCategory(models.Model):
    _inherit = 'product.category'

    order_type = fields.Many2one("order.type", string="Order Type")