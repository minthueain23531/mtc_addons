from odoo import models, fields, api, _, Command


class SaleOrderLine(models.Model):
    _inherit = "sale.order.line"

    packing_lists_line_ids = fields.One2many(
        'packing.lists.line', 'sale_line_id', string='Packing Lists Lines'
    )
    done_packing_qty = fields.Float(compute='compute_done_packing_qty')
    hide_sale_qty_uom = fields.Boolean(
        compute='_compute_hide_sale_qty_uom'
    )

    @api.depends(
        'product_template_id',
        'product_template_id.inventory_uom_id',
        'product_template_id.inventory_uom_id.is_ton_only'
    )
    def _compute_hide_sale_qty_uom(self):
        for line in self:
            line.hide_sale_qty_uom = bool(
                line.product_template_id
                and line.product_template_id.inventory_uom_id
                and line.product_template_id.inventory_uom_id.is_ton_only
            )
            print('line.hide_sale_qty_uom',line.hide_sale_qty_uom)

    def check_is_closed(self):
        return self.product_id.product_tmpl_id.type == 'service'

    @api.depends('packing_lists_line_ids', 'packing_lists_line_ids.packing_qty', 'packing_lists_line_ids.packing_lists_id.state')
    def compute_done_packing_qty(self):
        for rec in self:
            rec.done_packing_qty = rec.get_done_packing_qty()

    # def get_done_packing_qty(self):
    #     qty = 0
    #     for rec in self.packing_lists_line_ids.filtered(
    #                 lambda l: l.packing_lists_id.state != 'cancel'
    #             ):
    #         if not rec.original_uom == self.sale_uom_id:
    #             qty += rec.original_uom._compute_quantity(rec.original_qty, self.sale_uom_id, rounding_method='HALF-UP')
    #         else:
    #             qty += rec.original_qty
    #     return qty
    def get_done_packing_qty(self):
        qty = 0
        for rec in self.packing_lists_line_ids.filtered(
                    lambda l: l.packing_lists_id.state != 'cancel' and not l.packing_lists_id.to_skip_remaining_balance
                ):
            qty += rec.save_qty
        return qty

    def _action_launch_stock_rule(self, previous_product_uom_qty=False):
        for rec in self:
            # shipping_note_line = self.env['packing.lists.line'].search([('sale_line_id','=',rec.id)])
            if rec.order_id.order_type:
                return
            else:
                return super()._action_launch_stock_rule(previous_product_uom_qty)

    @api.depends('move_ids.state', 'move_ids.scrapped', 'move_ids.quantity', 'move_ids.product_uom')
    def _compute_qty_delivered(self):
        super(SaleOrderLine, self)._compute_qty_delivered()

        for line in self:  # TODO: maybe one day, this should be done in SQL for performance sake
            if line.qty_delivered_method == 'stock_move':
                qty = 0.0
                outgoing_moves, incoming_moves = line._get_outgoing_incoming_moves()
                for move in outgoing_moves:
                    if not move.picking_id.stock_sale_return_id:
                        if move.state != 'done':
                            continue
                        qty += move.product_uom._compute_quantity(move.quantity, line.product_uom,
                                                              rounding_method='HALF-UP')
                for move in incoming_moves:
                    if not move.picking_id.stock_sale_return_id:
                        if move.state != 'done':
                            continue
                        qty -= move.product_uom._compute_quantity(move.quantity, line.product_uom,
                                                              rounding_method='HALF-UP')
                line.qty_delivered = qty

    @api.depends('invoice_lines.move_id.state', 'invoice_lines.quantity')
    def _compute_qty_invoiced(self):
        """
        Compute the quantity invoiced. If case of a refund, the quantity invoiced is decreased. Note
        that this is the case only if the refund is generated from the SO and that is intentional: if
        a refund made would automatically decrease the invoiced quantity, then there is a risk of reinvoicing
        it automatically, which may not be wanted at all. That's why the refund has to be created from the SO
        """
        for line in self:
            qty_invoiced = 0.0
            for invoice_line in line._get_invoice_lines():
                if not invoice_line.move_id.stock_picking_id:
                    if invoice_line.move_id.state != 'cancel' or invoice_line.move_id.payment_state == 'invoicing_legacy':
                        if invoice_line.move_id.move_type == 'out_invoice':
                            qty_invoiced += invoice_line.product_uom_id._compute_quantity(invoice_line.quantity,
                                                                                          line.product_uom, rounding_method='HALF-UP')
                        elif invoice_line.move_id.move_type == 'out_refund':
                            qty_invoiced -= invoice_line.product_uom_id._compute_quantity(invoice_line.quantity,
                                                                                          line.product_uom, rounding_method='HALF-UP')
            line.qty_invoiced = qty_invoiced
