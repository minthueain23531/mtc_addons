from odoo import api, fields, models, _, Command
from odoo.exceptions import UserError


class InnovixDynamicApprovalMixin(models.AbstractModel):
    _name = 'innovix.dynamic.approval.mixin'
    _description = 'InnovixDynamicApprovalMixin'

    dynamic_approval_state_ids = fields.Many2many('innovix.dynamic.approval.state',
                                                  'innovix_dynamic_approval_state_rel')
    current_state_id = fields.Many2one('innovix.dynamic.approval.state')
    show_approval = fields.Boolean('Show approval', default=True, compute="_compute_show_approval")
    hide_approval = fields.Boolean(default=False, compute='_compute_show_approval')

    @api.depends('current_state_id', 'dynamic_approval_state_ids')
    def _compute_show_approval(self):
        """ Computes whether the approval button should be shown. """
        for rec in self:
            rec.hide_approval, rec.show_approval = False, False
            # rec.show_approval = False  # Default to False

            # Find the approval configuration for this model
            approvals = self.env['innovix.dynamic.approval'].sudo().search([('model_name', '=', rec._name)])
            if not approvals:
                continue  # No approval setup found

            # Find the correct approval configuration matching the selection field
            approval = approvals.filtered(lambda a: rec[a.selection_field_id.sudo().name] == a.selection_field_value_id.sudo().value)
            if not approval:
                continue  # No matching approval found
            # If it's the first approval (no current_state_id), check first approval step
            if not rec.current_state_id:
                # Sort approval lines by sequence and pick the first one
                first_approval = approval.approval_line_ids.sorted('sequence')[0]
                amount = self[approval.field_id.sudo().name] if approval.type == 'dynamic' else 0.0
                line_id = first_approval
                if line_id and (amount >= line_id.min_amount and amount <= line_id.max_amount and line_id.max_amount > 0 and line_id.min_amount <= line_id.max_amount) or (amount >= line_id.min_amount and line_id.max_amount == 0.0):
                    if rec[approval.selection_field_id.sudo().name] == approval.selection_field_value_id.sudo().value:
                        rec.hide_approval = True
                        rec.show_approval = True
                    if self.env.user.employee_id in first_approval.mapped('employee_ids'):
                        rec.show_approval = True
                        rec.hide_approval = False

                continue  # Exit after first approval check
            # Find the next approval step based on sequence
            next_approval = approval.approval_line_ids.sudo().filtered(
                lambda x: x.sequence == rec.current_state_id.sequence
            )
            if not next_approval:
                continue  # No next approval step found
            # Ensure the logged-in user is part of the next approval step
            if self.env.user.employee_id not in next_approval.mapped('employee_ids'):
                continue  # User not in approval employees, so do not show approval


            # Ensure the approval condition is met AND the user is in approval employees
            if (
                    rec[approval.selection_field_id.sudo().name] == approval.selection_field_value_id.sudo().value
                    and self.env.user.employee_id in next_approval.mapped(
                'employee_ids') and rec.dynamic_approval_state_ids.filtered(
                lambda x: x.sequence == rec.current_state_id.sequence + 1)
            ):
                next_approval = next_approval[0]
                amount = self[approval.field_id.sudo().name] if approval.type == 'dynamic' else 0.0
                line_id = next_approval
                if line_id and (amount >= line_id.min_amount and amount <= line_id.max_amount and line_id.max_amount > 0 and line_id.min_amount <= line_id.max_amount) or (amount >= line_id.min_amount and line_id.max_amount == 0.0):
                    rec.show_approval = True  # Show approval button

    def action_innovix_dynamic_approval(self):
        next_state = "Approve I"
        if self.current_state_id:
            next_state = self.env['innovix.dynamic.approval.state'].sudo().search([('id', ">", self.current_state_id.id)], order="id", limit=1).name
        return {
            'type': 'ir.actions.act_window',
            'res_model': 'innovix.dynamic.approval.wizard',
            'view_mode': 'form',
            'target': "new",
            'name': next_state,
            'context': {'active_id': self.id}
        }

    def _innovix_dynamic_approval(self):
        """Move to the next approval state in dynamic_approval_state_ids."""
        # self._compute_show_approval()
        self._create_psc_approval_lines()
        states = self.dynamic_approval_state_ids.sorted('sequence')  # Sort states by sequence

        if not states:
            raise UserError(_("No approval states are defined."))

        if not self.current_state_id:
            # First-time selection: Set to the first state in sequence
            self.current_state_id = states[0].id
        else:
            # Find the index of the current state
            current_index = states.ids.index(self.current_state_id.id) if self.current_state_id.id in states.ids else -1

            if current_index + 1 < len(states):
                # Move to the next state
                self.current_state_id = states[current_index + 1].id
            else:
                raise UserError(_("No next state available. Already in the last state."))

        # Find the approval configuration for this model
        approvals = self.env['innovix.dynamic.approval'].sudo().search([('model_name', '=', self._name)])
        if approvals:

            if self.current_state_id:
                current_approval = approvals[0]
                amount = self[current_approval.field_id.name] if current_approval.type == 'dynamic' else 0.0
                line_id = current_approval.approval_line_ids.filtered(lambda x: x.state_id == self.current_state_id)
                if line_id and amount > 0.0:
                    if not ((amount >= line_id.min_amount and amount <= line_id.max_amount and line_id.max_amount > 0 and line_id.min_amount <= line_id.max_amount) or (amount >= line_id.min_amount and line_id.max_amount == 0.0)):
                        raise UserError('You are not allow to approve this request.')

            # Find the correct approval configuration matching the selection field
            approval = approvals.filtered(
                lambda a: self[a.selection_field_id.sudo().name] == a.selection_field_value_id.sudo().value)

            if approval and len(states) > approval.required_approve_steps:

                amount = self[approval.field_id.name] if approval.type == 'dynamic' else 0.0
                line_id = approval.approval_line_ids.filtered(lambda x: x.state_id == self.current_state_id)
                if line_id and line_id.max_amount >= amount:
                    self.dynamic_approval_state_ids = self.dynamic_approval_state_ids.sorted('sequence').filtered(
                        lambda x: x.sequence <= approval.required_approve_steps)
        return {
            'approve': self.current_state_id.name,
            'effect': {
                'fadeout': 'slow',
                'message': _("State moved to %s" % self.current_state_id.name),
                'type': 'rainbow_man',
            }
        }

    @api.model_create_multi  # Correct way to support batch creation
    def create(self, vals_list):
        """Assign dynamic approval states based on approval configuration."""
        approvals = {
            rec.model_name: rec
            for rec in self.env['innovix.dynamic.approval'].sudo().search([('model_name', '=', self._name)], limit=1)
        }

        for values in vals_list:
            approval = approvals.get(self._name)
            if approval and approval.approval_line_ids:
                dynamic_approval_state_ids = approval.approval_line_ids.mapped('state_id').sorted('sequence').ids
                values['dynamic_approval_state_ids'] = [
                    Command.set(dynamic_approval_state_ids)]  # Correct Many2many update
        return super(InnovixDynamicApprovalMixin, self).create(vals_list)
