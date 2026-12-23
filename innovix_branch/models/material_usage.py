from odoo import fields, models, api


class MaterialUsage(models.Model):
    _inherit = 'material.usage'
    _description = 'Material Usage'

    branch_id = fields.Many2one('res.branch', string='Branch', required=True)

