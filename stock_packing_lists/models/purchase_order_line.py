from odoo import models, fields, api, _, Command


class PurchaseOrderLine(models.Model):
    _inherit = "purchase.order.line"

    packing_lists_line_ids = fields.One2many(
        'packing.lists.line', 'purchase_line_id', string='Packing Lists Lines'
    )
    tolerance_amt = fields.Float('Tolerance Amt', compute='compute_tolerance_amt', digits='Product Unit of Measure')
    tolerance_available_amt = fields.Float('Tolerance (Available))', compute='compute_tolerance_amt', digits='Product Unit of Measure')
    done_packing_qty = fields.Float(compute='compute_done_packing_qty', store=True,digits='Product Unit of Measure')

    @api.depends('packing_lists_line_ids', 'packing_lists_line_ids.packing_qty', 'packing_lists_line_ids.packing_lists_id.state')
    def compute_done_packing_qty(self):
        for rec in self:
            rec.done_packing_qty = rec.get_done_packing_qty()

    def get_done_packing_qty(self):
        qty = 0
        for rec in self.packing_lists_line_ids.filtered(
                    lambda l: l.packing_lists_id.state != 'cancel' and not l.packing_lists_id.to_skip_remaining_balance
                ):
            qty += rec.save_qty
        return qty

    def compute_tolerance_amt(self):
        for rec in self:
            amount = minus_amt = balance = 0.0
            if rec.product_qty > 0.0:
                if self.env.company.tolerance_per > 0.0:
                    amount = rec.product_qty * (self.env.company.tolerance_per/100)
            base_balance = rec.packing_lists_line_ids[0].po_balance if rec.packing_lists_line_ids else 0.0
            if base_balance < 0.0:
                minus_amt = base_balance
            if minus_amt:
                balance = rec.product_id.uom_id._compute_quantity(minus_amt, rec.product_uom, rounding_method='HALF-UP')
            rec.tolerance_available_amt = amount + balance
            rec.tolerance_amt = amount

    def is_allow(self):
        return self.product_id.product_tmpl_id.type != 'service'

    def check_is_closed(self):
        return False

    def _action_launch_stock_rule(self, previous_product_uom_qty=False):
        for rec in self:
            packing_lists_line = self.env['packing.lists.line'].search([('purchase_line_id', '=', rec.id)])
            if packing_lists_line:
                return
            else:
                return super()._action_launch_stock_rule(previous_product_uom_qty)

    @api.depends('move_ids.state', 'move_ids.product_uom', 'move_ids.quantity')
    def _compute_qty_received(self):
        from_stock_lines = self.filtered(lambda order_line: order_line.qty_received_method == 'stock_moves')
        super(PurchaseOrderLine, self - from_stock_lines)._compute_qty_received()
        for line in self:
            if line.qty_received_method == 'stock_moves':
                total = 0.0
                # In case of a BOM in kit, the products delivered do not correspond to the products in
                # the PO. Therefore, we can skip them since they will be handled later on.
                for move in line._get_po_line_moves():
                    if not move.picking_id.stock_return_id:
                        if move.state == 'done':
                            if move._is_purchase_return():
                                if move.to_refund:
                                    total -= move.product_uom._compute_quantity(move.quantity, line.product_uom,
                                                                                rounding_method='HALF-UP')
                            elif move.origin_returned_move_id and move.origin_returned_move_id._is_dropshipped() and not move._is_dropshipped_returned():
                                # Edge case: the dropship is returned to the stock, no to the supplier.
                                # In this case, the received quantity on the PO is set although we didn't
                                # receive the product physically in our stock. To avoid counting the
                                # quantity twice, we do nothing.
                                pass
                            elif move.origin_returned_move_id and move.origin_returned_move_id._is_purchase_return() and not move.to_refund:
                                pass
                            else:
                                total += move.product_uom._compute_quantity(move.quantity, line.product_uom,
                                                                            rounding_method='HALF-UP')
                    line._track_qty_received(total)
                    line.qty_received = total

    @api.depends('invoice_lines.move_id.state', 'invoice_lines.quantity', 'qty_received', 'product_uom_qty',
                 'order_id.state')
    def _compute_qty_invoiced(self):
        for line in self:
            # compute qty_invoiced
            qty = 0.0
            for inv_line in line._get_invoice_lines():
                if not inv_line.move_id.stock_picking_id:
                    if inv_line.move_id.state not in ['cancel'] or inv_line.move_id.payment_state == 'invoicing_legacy':
                        if inv_line.move_id.move_type == 'in_invoice':
                            qty += inv_line.product_uom_id._compute_quantity(inv_line.quantity, line.product_uom, rounding_method='HALF-UP')
                        elif inv_line.move_id.move_type == 'in_refund':
                            qty -= inv_line.product_uom_id._compute_quantity(inv_line.quantity, line.product_uom, rounding_method='HALF-UP')
                line.qty_invoiced = qty

            # compute qty_to_invoice
            if line.order_id.state in ['purchase', 'done']:
                if line.product_id.purchase_method == 'purchase':
                    line.qty_to_invoice = line.product_qty - line.qty_invoiced
                else:
                    line.qty_to_invoice = line.qty_received - line.qty_invoiced
            else:
                line.qty_to_invoice = 0
