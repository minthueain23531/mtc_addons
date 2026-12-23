# -*- coding: utf-8 -*-

from odoo import api, fields, models, _
from odoo.exceptions import ValidationError


class ProductPriceList(models.Model):
    _inherit = "product.pricelist"

    tax_type = fields.Selection([('non', 'Type B'), ('tax', 'Type A')], default='non', string='Voucher Type')
