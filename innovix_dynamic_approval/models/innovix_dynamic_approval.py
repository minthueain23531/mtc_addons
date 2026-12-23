from odoo import api, fields, models, _
from odoo.exceptions import ValidationError


class InnovixDynamicApproval(models.Model):
    _name = 'innovix.dynamic.approval'
    _description = 'InnovixDynamicApproval'
    _order = "id desc"
    _rec_name = 'model_id'

    type = fields.Selection([('static', 'Static'), ('dynamic', 'Dynamic')], string='Type', default='static')
    model_id = fields.Many2one('ir.model', 'Model')
    model_name = fields.Char(string='Model Name', related='model_id.model', readonly=True, store=True)

    selection_field_id = fields.Many2one('ir.model.fields')
    selection_field_value_id = fields.Many2one('ir.model.fields.selection')

    selection = fields.Selection([('static', 'Static'), ('dynamic', 'Dynamic')])
    field_id = fields.Many2one('ir.model.fields')
    required_approve_steps = fields.Integer(default=1,required=True)

    approval_line_ids = fields.One2many('innovix.dynamic.approval.line', 'dynamic_approval_id')

    # @api.constrains('model_id', 'selection_field_id', 'selection_field_value_id')
    # def _check_model_id(self):
    #     domain = [('model_id', '=', self.model_id.id), ('selection_field_id', '=', self.selection_field_id.id),
    #               ('selection_field_value_id', '=', self.selection_field_value_id.id)]
    #     if self.model_id and self.selection_field_id and self.selection_field_value_id and self.search_count(domain):
    #         raise ValidationError(_("This models and selection fields cannot be used together. it is already exists."))


class InnovixDynamicApprovalLine(models.Model):
    _name = 'innovix.dynamic.approval.line'
    _description = 'InnovixDynamicApprovalLine'

    dynamic_approval_id = fields.Many2one('innovix.dynamic.approval')
    employee_ids = fields.Many2many('hr.employee', 'innovix_dynamic_approval_employees_rel',
                                    'innovix_dynamic_approval_line_id', 'employee_id')
    sequence = fields.Integer(default=0)
    company_id = fields.Many2one('res.company', default=lambda self: self.env.company)
    currency_id = fields.Many2one('res.currency', string='Currency', related="company_id.currency_id")
    min_amount = fields.Monetary(currency_field='currency_id')
    max_amount = fields.Monetary(currency_field='currency_id')
    state_id = fields.Many2one('innovix.dynamic.approval.state', readonly=True)

    @api.model_create_multi
    def create(self, valslist):
        """Creates an approval line and ensures the state sequence is maintained."""
        result = super(InnovixDynamicApprovalLine, self).create(valslist)

        state_model = self.env['innovix.dynamic.approval.state']
        largest_sequence = state_model.search([], order="sequence desc", limit=1)
        for rec in result:
            current_sequence = rec.sequence + 1
            if not largest_sequence:
                largest_sequence = state_model.create({}).sequence
            if largest_sequence and largest_sequence.sequence < current_sequence:
                generate_sequence = current_sequence - largest_sequence.sequence

                for i in range(1, generate_sequence + 1):  # Ensure correct range
                    state_model.create({'sequence': largest_sequence.sequence + i})

            # Set the state based on the assigned sequence
            approval_state_id = state_model.search([('sequence', '=', current_sequence)], limit=1)
            if approval_state_id:
                rec.state_id = approval_state_id.id

        return result
