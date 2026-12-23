from odoo import fields, models


class InternalTransferOperationTypeWarningWizard(models.TransientModel):
    _name = 'internal.transfer.operation.type.warning.wizard'
    _description = 'Internal Transfer Operation Type Warning'

    picking_ids = fields.Many2many(
        'stock.picking',
        relation='internal_transfer_warn_picking_rel',
        column1='wizard_id',
        column2='picking_id',
        string='Internal Transfers',
        readonly=True,
    )

    def action_continue(self):
        self.ensure_one()
        self.picking_ids.with_context(
            skip_internal_transfer_operation_type_warning=True
        ).action_confirm()
        return {'type': 'ir.actions.act_window_close'}
