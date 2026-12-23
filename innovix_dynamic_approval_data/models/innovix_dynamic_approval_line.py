from odoo import api, fields, models, _, Command


class InnovixDynamicApprovalLine(models.Model):
    _inherit = 'innovix.dynamic.approval.line'

    psc_approval_id = fields.Many2one(
        'purchase.supplier.comparison',
        string='Purchase Supplier Comparison',
        ondelete='cascade',
    )

    approver_ids = fields.Many2many(
        'hr.employee',
        string='Approvers',
        readonly=True,
    )

    level = fields.Integer(
        string='Level',
        readonly=True,
    )

    approved_id = fields.Many2one(
        'hr.employee',
        string='Approved Person',
        readonly=True,
    )

    approved_date = fields.Datetime(
        string='Approved Date',
        readonly=True,
    )