from odoo import api, fields, models


class InnovixDynamicApprovalWizard(models.TransientModel):
    _inherit = 'innovix.dynamic.approval.wizard'

    def action_approve(self):

        res = super().action_approve()

        active_model = self.env.context.get('active_model')
        active_id = self.env.context.get('active_id')

        if (
            active_model != 'purchase.supplier.comparison'
            or not active_id
        ):
            return res

        record = self.env[
            'purchase.supplier.comparison'
        ].browse(active_id)

        if not record.exists():
            return res

        state = record.dynamic_approval_state_ids.filtered(
            lambda s: s == record.current_state_id
        )[:1]

        if not state:
            return res

        level = state.sequence

        employee = self.env.user.employee_id

        if not employee:
            return res

        # Existing approval fields
        record.write({
            f'approve_{level}_id': employee.id,
        })

        if self.signature:
            record.write({
                f'approve_{level}_signature': self.signature,
            })

        if self.remark:
            record.write({
                f'approve_{level}_remark': self.remark,
            })

        # Find PSC approval display line
        approval_line = record.approval_line_ids.filtered(
            lambda line:
            line.level == level
            and employee in line.approver_ids
            and not line.approved_id
        )[:1]

        if approval_line:
            approval_line.write({
                'approved_id': employee.id,
                'approved_date': fields.Datetime.now(),
            })
        final_level = max(
            record.dynamic_approval_state_ids.mapped('sequence'),
            default=0,
        )
        pa = record.picked_purchase_requisition_id
        if pa and level == final_level:
            pa.write({
                'state': 'confirmed',
            })

        return res
