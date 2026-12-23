from odoo import api, fields, models
from odoo.exceptions import ValidationError
from .m2m_mixin import Many2manyDynamicRelation


class InnovixApproverMixin(models.AbstractModel):
    _name = 'innovix.approver.mixin'
    _description = 'InnovixApproverMixin'

    approved_1_employee_id = fields.Many2one('hr.employee', tracking=True, readonly=True)
    approved_1_signature = fields.Binary()
    approved_2_employee_id = fields.Many2one('hr.employee', tracking=True, readonly=True)
    approved_2_signature = fields.Binary()
    approved_3_employee_id = fields.Many2one('hr.employee', tracking=True, readonly=True)
    approved_3_signature = fields.Binary()
    approved_4_employee_id = fields.Many2one('hr.employee', tracking=True, readonly=True)
    approved_4_signature = fields.Binary()
    approved_5_employee_id = fields.Many2one('hr.employee', tracking=True, readonly=True)
    approved_5_signature = fields.Binary()
    approved_6_employee_id = fields.Many2one('hr.employee', tracking=True, readonly=True)
    approved_6_signature = fields.Binary()



    approver_1_ids = Many2manyDynamicRelation('hr.employee',column1='employee_id',column2='approver_1_id',
                                              string="Approver I",
                                              domain=lambda self: [('id', 'in', self.env.company.approver_1_ids.ids)])
    approver_2_ids = Many2manyDynamicRelation('hr.employee', column1='employee_id', column2='approver_2_id',
                                              string="Approver II",
                                              domain=lambda self: [('id', 'in', self.env.company.approver_2_ids.ids)])
    approver_3_ids = Many2manyDynamicRelation('hr.employee', column1='employee_id', column2='approver_3_id',
                                              string="Approver III",
                                              domain=lambda self: [('id', 'in', self.env.company.approver_3_ids.ids)])
    approver_4_ids = Many2manyDynamicRelation('hr.employee', column1='employee_id', column2='approver_4_id',
                                              string="Approver IV",
                                              domain=lambda self: [('id', 'in', self.env.company.approver_4_ids.ids)])
    approver_5_ids = Many2manyDynamicRelation('hr.employee', column1='employee_id', column2='approver_5_id',
                                              string="Approver V",
                                              domain=lambda self: [('id', 'in', self.env.company.approver_5_ids.ids)])
    approver_6_ids = Many2manyDynamicRelation('hr.employee', column1='employee_id', column2='approver_6_id',
                                              string="Approver VI",
                                              domain=lambda self: [('id', 'in', self.env.company.approver_6_ids.ids)])

    def _check_validation(self, level):
        if self.env.user.employee_id.id not in self[f"approver_{level}_ids"].ids:
            raise ValidationError('You are not allow to approve. Please contact to Administrator')
        if not self[f"approved_{level}_signature"]:
            raise ValidationError('Please confirm the signature.')

    def _action_approve(self, level=1):
        self._check_validation(level=level)
        self[f"approved_{level}_employee_id"] = self.env.user.employee_id

    def action_approve_1(self):
        return self._action_approve(level=1)

    def action_approve_2(self):
        return self._action_approve(level=2)

    def action_approve_3(self):
        return self._action_approve(level=3)

    def action_approve_4(self):
        return self._action_approve(level=4)

    def action_approve_5(self):
        return self._action_approve(level=5)

    def action_approve_6(self):
        return self._action_approve(level=6)