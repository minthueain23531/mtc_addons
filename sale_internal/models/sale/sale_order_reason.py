import re

from odoo import api, fields, models


class SaleOrderReason(models.Model):
    _name = 'sale.order.reason'
    _description = 'Sales Order Closure Reason'
    _order = 'name'

    name = fields.Char(required=True, translate=True)
    reason_type = fields.Selection([
        ('cancel', 'Cancel'),
        ('close', 'Close Sales Order'),
        ('line_close', 'Close Sales Order Line'),
    ], required=True, default='cancel', index=True)
    active = fields.Boolean(default=True)

    _sql_constraints = [
        ('reason_name_type_unique', 'unique(name, reason_type)',
         'A reason with this name already exists for this operation.'),
    ]


class DialogBoxWizard(models.TransientModel):
    _inherit = 'dialog.box.wizard'

    reason_id = fields.Many2one('sale.order.reason', string='Reason')

    @api.onchange('reason_id')
    def _onchange_reason_id(self):
        if not self.reason_id:
            return
        # Keep dialog_wizard's required confirmation text harmless; pass the
        # selected master record by ID rather than interpolating its name.
        operation = self.env.context.get('reason_operation')
        self.name = 'selected'
        self.action = re.sub(
            r"with_context\(.*?\)",
            "with_context(reason_operation=%r, reason_id=%d, name='selected')"
            % (operation, self.reason_id.id),
            self.action,
            count=1,
        )
