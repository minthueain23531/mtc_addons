from odoo import api, fields, models


class ResConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'

    approver_1_ids = fields.Many2many('hr.employee', string="Approver I", related='company_id.approver_1_ids', readonly=False)
    approver_2_ids = fields.Many2many('hr.employee', string="Approver II", related='company_id.approver_2_ids', readonly=False)
    approver_3_ids = fields.Many2many('hr.employee', string="Approver III", related='company_id.approver_3_ids', readonly=False)
    approver_4_ids = fields.Many2many('hr.employee', string="Approver IV", related='company_id.approver_4_ids', readonly=False)
    approver_5_ids = fields.Many2many('hr.employee', string="Approver V", related='company_id.approver_5_ids', readonly=False)
    approver_6_ids = fields.Many2many('hr.employee', string="Approver VI", related='company_id.approver_6_ids', readonly=False)
