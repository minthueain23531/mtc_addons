from odoo import api, fields, models


class PackingListBackorderConfirmation(models.TransientModel):
    _name = 'packing.list.backorder.confirmation'
    _description = 'Packing List Backorder Confirmation'

    packing_list_id = fields.Many2one('packing.lists', string='Packing List', required=True, readonly=True)
    picking_id = fields.Many2one('stock.picking', string='Generated Transfer', required=True, readonly=True)
    message_title = fields.Char(compute='_compute_message')
    message_body = fields.Char(compute='_compute_message')

    @api.depends('packing_list_id.type')
    def _compute_message(self):
        for wizard in self:
            if wizard.packing_list_id.type == 'receipt':
                wizard.message_title = 'Remaining packed quantity exists.'
                wizard.message_body = 'Do you want to create a new packing list for the remaining quantity?'
            else:
                wizard.message_title = 'Remaining shipping quantity exists.'
                wizard.message_body = 'Do you want to create a new shipping note for the remaining quantity?'

    def _open_picking_action(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': 'Picking',
            'res_model': 'stock.picking',
            'res_id': self.picking_id.id,
            'view_mode': 'form',
            'target': 'current',
        }

    def action_create_backorder(self):
        self.ensure_one()
        self.packing_list_id.with_context(
            skip_packing_list_backorder_wizard=True
        )._generate_backorder()
        return self._open_picking_action()

    def action_cancel_backorder(self):
        self.ensure_one()
        self.packing_list_id._apply_no_backorder_quantities()
        return self._open_picking_action()
