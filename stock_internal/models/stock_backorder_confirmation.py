from odoo import models, fields, _
from odoo.exceptions import UserError

class StockBackorderConfirmation(models.TransientModel):
    _inherit = 'stock.backorder.confirmation'

    def process_cancel_backorder(self):
        # Call original logic
        res = super().process_cancel_backorder()

        # Log history on each related picking
        for wizard in self:
            for picking in wizard.pick_ids:
                picking.message_post(
                    body=_("Using the No Backorder Button."),
                    message_type='comment'
                )

        return res

    def action_manual_close_wizard(self):
        picking_ids = self.pick_ids.ids  # or however you're tracking pickings
        res = self.env['dialog.box.wizard'].open_dialog(
            message='Are You Sure to Close?',
            action='self.env["stock.backorder.confirmation"].browse(%(val)s).with_context({"rollback": True, "button_validate_picking_ids": %(pickings)s}).process_cancel_backorder()' % {
                'val': self.id,
                'pickings': picking_ids
            },
            title='Confirm request:',
            mode='cancel_confirm',
            confirm_text=True,
        )
        return res


