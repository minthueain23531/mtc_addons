# -*- coding: utf-8 -*-

from odoo import api, fields, models, _
from odoo.exceptions import ValidationError


class AccountMove(models.Model):
    _inherit = "account.move"

    tax_type = fields.Selection([('non', 'Type B'), ('tax', 'Type A')], default='tax')

    @api.depends('tax_type')
    def _compute_name(self):
        return super()._compute_name()
