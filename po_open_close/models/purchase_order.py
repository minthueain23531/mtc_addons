from odoo import api, fields, models, _
from odoo.exceptions import UserError, ValidationError
from odoo.tools import groupby, float_is_zero


class PurchaseOrder(models.Model):
    _inherit = 'purchase.order'

    po_state = fields.Selection([('open', 'Open'), ('closed', 'Closed')], default='open')

    def action_close_purchase_order(self):
        """ Close a purchase order """
        for rec in self:
            name = self.env.context.get('name')
            if name:
                self.write({'reason': name})
            moves = rec.order_line.mapped('move_ids').filtered(lambda m: m.state != 'done')
            unpaid_invoices = rec.invoice_ids.filtered(lambda x: x.status_in_payment not in ['paid', 'cancel'])
            for move in moves:
                move._action_cancel()
            for line in rec.order_line:
                if line.product_qty and (line.product_qty > line.qty_received):
                    if (line.qty_received != line.qty_invoiced) or unpaid_invoices:
                        raise UserError(_("Please Create Invoice First Before Purchase Order Closed."))
                    data = {'qty_received': 0, 'product_qty': line.product_qty - line.qty_received,
                            'po_state': 'closed'}
                    line.copy(data)
                    line.product_qty = line.qty_received
            rec.po_state = 'closed'

    def action_close_wizard(self):
        # Confirmation Msg
        res = self.env['dialog.box.wizard'].open_dialog(
            message='Are You Sure to Close?',
            action='self.env["purchase.order"].browse(%(val)s).with_context({"rollback": True,"name": "%(name)s"}).action_close_purchase_order()' % {
                'val': self.id,
                'name': self.name},
            title='Confirm request:',
            mode='cancel_confirm',
            confirm_text=True,
        )
        return res


class PurchaseOrderLine(models.Model):
    _inherit = 'purchase.order.line'

    po_state = fields.Selection([('open', 'Open'), ('closed', 'Closed')], default='open')

    def _prepare_account_move_line(self, move=False):
        res = super(PurchaseOrderLine, self)._prepare_account_move_line(move=move)
        if self.po_state == 'open':
            res.update({'quantity': self.qty_received-self.qty_invoiced})
        else:
            raise ValidationError(_("Purchase Order is already Closed."))
        return res
