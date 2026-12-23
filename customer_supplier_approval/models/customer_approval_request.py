from odoo import models, fields, api, _
from odoo.exceptions import ValidationError


class CustomerApprovalRequest(models.Model):
    _name = 'customer.approval.request'
    _description = 'Customer Approval Request'
    _inherit = ['mail.thread', 'mail.activity.mixin']  # Enable chatter and activities

    partner_id = fields.Many2one(
        'res.partner', string='Customer', required=True, tracking=True
    )
    request_date = fields.Datetime(
        string='Request Date', default=fields.Datetime.now, tracking=True
    )
    requested_by = fields.Many2one(
        'res.users', string='Requested By', default=lambda self: self.env.user, tracking=True
    )
    state = fields.Selection(
        [('draft', 'Draft'), ('pending', 'Pending'), ('approved', 'Approved'), ('rejected', 'Rejected')],
        string='Status', default='draft', tracking=True
    )
    reason = fields.Text(string='Reason for Approval', tracking=True)
    approval_date = fields.Datetime(string='Approval Date', readonly=True)
    approved_by = fields.Many2one('res.users', string='Approved By', readonly=True)
    is_customer = fields.Boolean(compute="_compute_is_customer", store=False)

    @api.depends('partner_id')
    def _compute_is_customer(self):
        for rec in self:
            rec.is_customer = rec.partner_id.customer_rank > 0 if rec.partner_id else False

    def action_submit(self):
        """Submit the approval request."""
        for rec in self:
            if rec.state != 'draft':
                raise ValidationError(_("Only draft requests can be submitted."))
            rec.write({'state': 'pending'})
            # Log a note in the chatter
            rec.message_post(body=_("Approval request submitted by %s.") % rec.requested_by.name)

    def action_approve(self):
        """Approve the request."""
        for rec in self:
            if rec.state != 'pending':
                raise ValidationError(_("Only pending requests can be approved."))
            rec.write({
                'state': 'approved',
                'approval_date': fields.Datetime.now(),
                'approved_by': self.env.user.id,
            })
            # Log a note in the chatter
            rec.message_post(body=_("Approval request approved by %s.") % self.env.user.name)
            # Update the customer's state (if needed)
            rec.partner_id.write({'state': 'approved'})

    def action_reject(self):
        """Reject the request."""
        for rec in self:
            if rec.state != 'pending':
                raise ValidationError(_("Only pending requests can be rejected."))
            rec.write({'state': 'rejected'})
            # Log a note in the chatter
            rec.message_post(body=_("Approval request rejected by %s.") % self.env.user.name)