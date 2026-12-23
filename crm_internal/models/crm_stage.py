from odoo import _, api, fields, models

class CrmStage(models.Model):
    _inherit = 'crm.stage'

    is_quotation_stage = fields.Boolean(
        string='Quotation Stage'
    )