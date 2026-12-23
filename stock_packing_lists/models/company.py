from odoo import api, fields, models


class ResCompany(models.Model):
    _inherit = "res.company"

    tolerance_per = fields.Float('Tolerance %')
