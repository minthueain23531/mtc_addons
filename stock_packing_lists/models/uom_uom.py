from odoo import models, fields


class Uom(models.Model):
    _inherit = "uom.uom"

    is_ton_only = fields.Boolean(string="Is Ton Only ", default=False)