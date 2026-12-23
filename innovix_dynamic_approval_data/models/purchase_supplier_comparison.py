from odoo import api, fields, models
import logging

_logger = logging.getLogger(__name__)

class PurchaseSupplierComparison(models.Model):
    _name = 'purchase.supplier.comparison'
    _inherit = ['purchase.supplier.comparison','innovix.dynamic.approval.mixin']

    dynamic_approval_state_ids = fields.Many2many('innovix.dynamic.approval.state','innovix_dynamic_approval_psc_rel',readonly=True)
    approve_1_id=fields.Many2one('hr.employee',string='Approved I',readonly=True)
    approve_1_signature=fields.Binary(readonly=True)
    approve_1_remark=fields.Text(readonly=True)

    approve_2_id=fields.Many2one('hr.employee',string='Approved II',readonly=True)
    approve_2_signature = fields.Binary()
    approve_2_remark = fields.Text()

    approve_3_id=fields.Many2one('hr.employee',string='Approved III',readonly=True)
    approve_3_signature = fields.Binary(readonly=True)
    approve_3_remark = fields.Text(readonly=True)

    approve_4_id=fields.Many2one('hr.employee',string='Approved IV',readonly=True)
    approve_4_signature = fields.Binary(readonly=True)
    approve_4_remark = fields.Text(readonly=True)

    approve_5_id=fields.Many2one('hr.employee',string='Approved V',readonly=True)
    approve_5_signature = fields.Binary(readonly=True)
    approve_5_remark = fields.Text(readonly=True)

    approve_6_id=fields.Many2one('hr.employee',string='Approved VI',readonly=True)
    approve_6_signature = fields.Binary(readonly=True)
    approve_6_remark = fields.Text(readonly=True)

    approve_7_id=fields.Many2one('hr.employee',string='Approved VII',readonly=True)
    approve_7_signature = fields.Binary(readonly=True)
    approve_7_remark = fields.Text(readonly=True)

    approval_status = fields.Char(
        compute="_compute_approval_status",
        store=False,
    )
    approval_line_ids = fields.One2many(
        'innovix.dynamic.approval.line',
        'psc_approval_id',
        string='To Approve Persons',
        readonly=True,
        copy=False,
    )

    def _create_psc_approval_lines(self):

        Approval = self.env[
            'innovix.dynamic.approval'
        ].sudo()

        ApprovalLine = self.env[
            'innovix.dynamic.approval.line'
        ].sudo()

        for record in self:

            # Already created
            if record.approval_line_ids:
                continue

            approvals = Approval.search([
                ('model_name', '=', record._name),
            ])

            if not approvals:
                continue

            applicable_approvals = approvals.filtered(
                lambda approval: (
                        not approval.selection_field_id
                        or not approval.selection_field_value_id
                        or record[
                            approval.selection_field_id.name
                        ] == approval.selection_field_value_id.value
                )
            )

            if not applicable_approvals:
                continue

            vals_list = []
            level = 1
            for approval in applicable_approvals:

                for config_line in approval.approval_line_ids.sorted('sequence'):
                    vals_list.append({
                        'psc_approval_id': record.id,

                        'approver_ids': [
                            (6, 0, config_line.employee_ids.ids)
                        ],
                        'level': level,
                        'approved_id': False,
                        'approved_date': False,
                        'sequence': config_line.sequence,
                        'company_id': config_line.company_id.id,
                        'min_amount': config_line.min_amount,
                        'max_amount': config_line.max_amount,
                        'state_id': config_line.state_id.id,
                    })
                    level += 1
            if vals_list:
                ApprovalLine.create(vals_list)

    @api.depends(
        'state',
        'approve_1_id',
        'approve_2_id',
        'approve_3_id',
        'approve_4_id',
        'approve_5_id',
        'approve_6_id',
        'approve_7_id',
    )
    def _compute_approval_status(self):
        for rec in self:
            if rec.state == 'done':
                rec.approval_status = 'Done'
            elif rec.approve_7_id:
                rec.approval_status = 'Level 7 Approved'
            elif rec.approve_6_id:
                rec.approval_status = 'Level 6 Approved'
            elif rec.approve_5_id:
                rec.approval_status = 'Level 5 Approved'
            elif rec.approve_4_id:
                rec.approval_status = 'Level 4 Approved'
            elif rec.approve_3_id:
                rec.approval_status = 'Level 3 Approved'
            elif rec.approve_2_id:
                rec.approval_status = 'Level 2 Approved'
            elif rec.approve_1_id:
                rec.approval_status = 'Level 1 Approved'
            else:
                rec.approval_status = 'Draft'

    @api.constrains('current_state_id')
    def check_current_state_comparisoin(self):
        for rec in self:
            if self._name == 'purchase.supplier.comparison':
                amount = rec.picked_pa_total
                domain = [
                    ('dynamic_approval_id.model_id.model', '=', self._name),
                    ('min_amount', '<=', amount),
                    '|',
                        '&',
                            ('max_amount', '>=', amount),
                            ('max_amount', '>', 0),
                        ('max_amount', '=', 0.0)
                ]
                last_approve_id = self.env['innovix.dynamic.approval.line'].sudo().search(domain, order='sequence desc', limit=1)
                if last_approve_id:
                    # if rec.state == 'picked' and not rec.show_approval and rec.current_state_id == last_approve_id.state_id:
                    if rec.state == 'picked' and not rec.show_approval and rec.current_state_id == last_approve_id.state_id:
                        rec.state = 'approved'
                        if not rec.picked_purchase_requisition_id:
                            print ("MAKEERROR", NOTPICKEDYET)
                        rec._confirm_picked_requisition()
