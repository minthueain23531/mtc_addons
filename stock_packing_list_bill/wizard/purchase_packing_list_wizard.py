from odoo import api, fields, models, _
from odoo.exceptions import UserError
from odoo.tools.float_utils import float_is_zero


class PurchasePackingListWizard(models.TransientModel):
    _name = 'purchase.packing.list.wizard'
    _description = 'Purchase Packing List Wizard'

    purchase_order_id = fields.Many2one('purchase.order', string='Purchase Order')
    packing_lists_ids = fields.Many2many('packing.lists', string='Packings')


    def action_create_bill(self):
        order = self.purchase_order_id
        if order.invoice_status != 'to invoice':
            raise UserError('Wrong invoice status')
        order = order.with_company(order.company_id)
        invoice_vals_list = []
        existing_moves = order.invoice_ids.filtered(lambda move: move.status_in_payment != 'cancel')
        service_line_pending = False if existing_moves else True
        active_line_vals = []
        # packing list lines bill create
        for list in self.packing_lists_ids:
            sequence = 10
            invoice_vals = order._prepare_invoice()
            invoice_vals['packing_lists_id'] = list.id

            # service line bill create for 1 time
            service_lines = order.order_line.filtered(
                lambda line: line.product_id.type == 'service' and line.qty_to_invoice > 0)
            for sl in service_lines:
                # if service_line_pending:
                service_line_vals = sl._prepare_account_move_line()
                service_line_vals.update({'sequence': sequence})
                invoice_vals['invoice_line_ids'].append((0, 0, service_line_vals))
                sequence += 1
            # service_line_pending = False

            # packing list lines bill create
            for list_line in list.packing_lists_line_ids:
                purchase_line = list_line.purchase_line_id
                line_vals = purchase_line._prepare_account_move_line()
                qty = list_line.uom_id._compute_quantity(list_line.packing_qty, purchase_line.product_uom, rounding_method='HALF-UP')

                if qty > 0.0:
                    line_vals.update({'sequence': sequence, 'quantity': qty, 'packing_list_line_id': list_line.id})
                else:
                    line_vals = {}
                if line_vals:
                    active_line_vals.append(line_vals)
                    invoice_vals['invoice_line_ids'].append((0, 0, line_vals))
                    sequence += 1
            invoice_vals_list.append(invoice_vals)
        if not active_line_vals:
            raise UserError('Invoice Lines cannot be empty')
        if not invoice_vals_list:
            # raise UserError(_('There is no invoiceable line. If a product has a control policy based on received quantity, please make sure that a quantity has been received.'))
            return order.action_create_invoice()

        moves = self.env['account.move']
        AccountMove = self.env['account.move'].with_context(default_move_type='in_invoice')
        for vals in invoice_vals_list:
            moves |= AccountMove.with_company(vals['company_id']).create(vals)

        for move in moves:
            move.packing_lists_id.move_id = move

        return order.action_view_invoice(moves)

