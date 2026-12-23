# -*- coding: utf-8 -*-

from odoo import _, api, fields, models

class PurchaseSequenceType(models.Model):
    _name = 'purchase.sequence.type'
    _description = 'Purchase Sequence Type'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    
    name = fields.Char(string='Name', required=True)
    short_code = fields.Char(string='Short Code', required=True)
    is_local = fields.Boolean(string='Is Local', default=False)
    is_foreign = fields.Boolean(string='Is Foreign', default=False)
    is_admin = fields.Boolean(string='Is Admin', default=False)
