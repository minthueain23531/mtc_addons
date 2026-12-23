from odoo import api, fields, models, Command, _
from odoo.exceptions import UserError, ValidationError


class SaleOrder(models.Model):
    _inherit = 'sale.order'

    selected_picking_ids = fields.Many2many(
        'stock.picking',
        'selected_pick_rel',
        'move_id',
        'pick_id',
        string="Select Delivery(s)"
    )

    def _get_invoiceable_lines(self, final=False):
        lines = super()._get_invoiceable_lines(final=final)
        to_add = lines.filtered(lambda x: x.display_type == 'line_section' or not x.product_id or x.product_id.type != 'consu')
        if self.selected_picking_ids:
            to_match_ids = self.selected_picking_ids.move_ids_without_package.sale_line_id.ids
            lines = lines.filtered(lambda x: x.id in to_match_ids)
            # if to_add:
            #     lines = lines | to_add
        if to_add:
            lines = lines | to_add
        return lines

    def _prepare_invoice(self):
        res = super()._prepare_invoice()

        if self.selected_picking_ids:
            picking = self.selected_picking_ids[0]

            res.update({
                'ref_picking_ids': [(6, 0, self.selected_picking_ids.ids)],
                'delivery_date': picking.scheduled_date,
                'do_delivery_date': picking.delivery_date,
                'order_confirm_date': picking.order_confirm_date,
            })


        return res


class SaleOrderLine(models.Model):
    _inherit = 'sale.order.line'

    def _prepare_invoice_line(self, **optional_values):
        res = super()._prepare_invoice_line(**optional_values)
        qty_to_invoice = 0.0
        if self.order_id.selected_picking_ids and self.move_ids:
            for move in self.move_ids:
                if move.picking_id.id in self.order_id.selected_picking_ids.ids:
                    qty = move.product_uom._compute_quantity(move.quantity, self.product_uom, rounding_method='HALF-UP')
                    if qty <= self.qty_to_invoice:
                        qty_to_invoice += qty
        if qty_to_invoice > 0.0:
            res.update({'quantity': qty_to_invoice})
        return res


