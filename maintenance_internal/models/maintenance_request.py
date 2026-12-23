from odoo import models, fields, api
from odoo.exceptions import ValidationError


class MaintenanceRequest(models.Model):
    _inherit = 'maintenance.request'
    _description = 'Maintenance Request'

    def _approver_1_ids_domain(self):
        return [('id', 'in', self.env.company.approver_1_ids.ids)]

    def _approver_2_ids_domain(self):
        return [('id', 'in', self.env.company.approver_2_ids.ids)]

    def _approver_3_ids_domain(self):
        return [('id', 'in', self.env.company.approver_3_ids.ids)]

    machine_no = fields.Char(string='Machine No')
    approver_1_ids = fields.Many2many(
        'hr.employee',
        'rel_maintenance_approver_1',
        'maintenance_employee_id',
        'approver_1_id',
        string="Approver I",
        domain=_approver_1_ids_domain,
        required=True
    )
    approver_2_ids = fields.Many2many(
        'hr.employee',
        'rel_maintenance_approver_2',
        'maintenance_employee_id',
        'approver_2_id',
        string="Approver II",
        domain=_approver_2_ids_domain,
        required=True
    )
    approver_3_ids = fields.Many2many(
        'hr.employee',
        'rel_maintenance_approver_3',
        'maintenance_employee_id',
        'approver_3_id',
        string="Approver III",
        domain=_approver_3_ids_domain,
        required=True
    )

    def action_approve_1(self):
        if self.env.user.employee_id.id not in self.approver_1_ids.ids:
            raise ValidationError('You are not allow to approve. Please contact to Administrator')
        self.write({'stage_id': 5})

    def action_approve_2(self):
        if self.env.user.employee_id.id not in self.approver_2_ids.ids:
            raise ValidationError('You are not allow to approve. Please contact to Administrator')
        self.write({'stage_id': 6})

    def action_approve_3(self):
        if self.env.user.employee_id.id not in self.approver_3_ids.ids:
            raise ValidationError('You are not allow to approve. Please contact to Administrator')
        self.write({'stage_id': 2})