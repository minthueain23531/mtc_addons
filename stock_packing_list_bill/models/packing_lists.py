from odoo import api, fields, models
from odoo.exceptions import ValidationError


class PackingList(models.Model):
    _inherit = 'packing.lists'

    move_id = fields.Many2one('account.move', string='Account Ref', copy=False)
    billing_status = fields.Selection(
        related='move_id.status_in_payment',
        string='Billing Status',
        store=True, copy=False
    )

    def action_draft(self):
        if self.move_id and self.type == 'receipt':
            raise ValidationError("Billed packing lists cannot be reset to draft")
        return super().action_draft()

    def action_cancel(self):
        if self.move_id and self.type == 'receipt':
            raise ValidationError("Billed packing lists cannot be Cancel")
        return super().action_cancel()
