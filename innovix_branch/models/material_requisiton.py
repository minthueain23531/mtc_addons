from odoo import fields, models


class MaterialRequisition(models.Model):
    _inherit = "material.requisition"
    _description = 'Material Requisition'

    branch_id = fields.Many2one('res.branch',string='Branch')
