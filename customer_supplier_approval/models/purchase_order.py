# -*- coding: utf-8 -*-

from odoo import fields, models


class PurchaseOrder(models.Model):
    """Add domain value for field partner_id in purchase order model """
    _inherit = 'purchase.order'

    partner_id = fields.Many2one("res.partner", string='Vendor',
                                 domain="[('state', '=', 'approved'), ('supplier_rank', '>', 0)]",
                                 help="We can see the approved partner here")
