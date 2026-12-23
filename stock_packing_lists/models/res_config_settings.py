from odoo import api, fields, models


class ResConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'

    tolerance_per = fields.Float('Tolerance %', related='company_id.tolerance_per', readonly=False)
