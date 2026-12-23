from odoo import api, fields, models
import logging

_logger = logging.getLogger(__name__)


class SaleOrder(models.Model):
    _inherit = "sale.order"

    markup = fields.Monetary(
        "Markup", compute='_compute_markup', store=False, currency_field='currency_id'
    )
    markup_percent = fields.Float(
        "Markup (%)", compute='_compute_markup', store=False
    )

    # @api.depends('order_line.margin', 'amount_untaxed')
    # def _compute_margin(self):
    #     res = super()._compute_margin()
    #     if not all(self._ids):
    #         for order in self:
    #             order.margin = order.amount_untaxed and sum(order.order_line.mapped('margin')) / order.amount_untaxed
    #             order.margin_percent = order.amount_untaxed and sum(order.order_line.mapped('margin')) / order.amount_untaxed
    #     else:
    #         # On batch records recomputation (e.g. at install), compute the margins
    #         # with a single read_group query for better performance.
    #         # This isn't done in an onchange environment because (part of) the data
    #         # may not be stored in database (new records or unsaved modifications).
    #         grouped_order_lines_data = self.env['sale.order.line']._read_group(
    #             [
    #                 ('order_id', 'in', self.ids),
    #             ], ['order_id'], ['margin:sum'])
    #         mapped_data = {order.id: margin for order, margin in grouped_order_lines_data}
    #         for order in self:
    #             order.margin = order.amount_untaxed and mapped_data.get(order.id, 0.0) / order.amount_untaxed
    #             order.margin_percent = order.amount_untaxed and mapped_data.get(order.id, 0.0) / order.amount_untaxed
    #     return res

    @api.depends('order_line.margin', 'amount_untaxed')
    def _compute_margin(self):
        for rec in self:
            sale_price = rec.amount_untaxed
            purchase_price = sum(
                                line.purchase_price * line.product_uom_qty
                                for line in rec.order_line
                            )
            sale_price = 1 if sale_price == 0 else sale_price
            rec.margin = (sale_price - purchase_price) / sale_price
            rec.margin_percent = rec.margin

    @api.depends('order_line.markup', 'amount_untaxed')
    def _compute_markup(self):
        for rec in self:
            sale_price = rec.amount_untaxed
            purchase_price = sum(
                                line.purchase_price * line.product_uom_qty
                                for line in rec.order_line
                            )
            purchase_price = 1 if purchase_price == 0 else purchase_price
            rec.markup = (sale_price - purchase_price) / purchase_price
            rec.markup_percent = rec.markup

    # @api.depends('order_line.markup', 'amount_untaxed')
    # def _compute_markup(self):
    #     if not all(self._ids):
    #         for order in self:
    #             order.markup = sum(order.order_line.mapped('markup'))
    #             # order.markup_percent = order.amount_untaxed and order.markup / order.amount_untaxed
    #             order.markup_percent = order.amount_untaxed and order.markup * 100
    #     else:
    #         grouped_order_lines_data = self.env['sale.order.line']._read_group(
    #             [
    #                 ('order_id', 'in', self.ids),
    #             ], ['order_id'], ['markup:sum'])
    #         mapped_data = {order.id: margin for order, margin in grouped_order_lines_data}
    #         for order in self:
    #             order.markup = mapped_data.get(order.id, 0.0)
    #             # order.markup_percent = order.amount_untaxed and order.margin / order.amount_untaxed
    #             order.markup_percent = order.markup


class SaleOrderLine(models.Model):
    _inherit = "sale.order.line"

    markup = fields.Float(
        "Markup", compute='_compute_markup', digits='Product Price',
        store=True, groups="base.group_user", precompute=True
    )
    markup_percent = fields.Float(
        "Margin (%)", compute='_compute_markup', store=True,  # Renamed for clarity
        groups="base.group_user", precompute=True
    )

    @api.depends('price_subtotal', 'product_uom_qty', 'purchase_price')
    def _compute_markup(self):
        for line in self:
            total_cost = line.purchase_price * line.product_uom_qty
            if total_cost:
                line.markup = (line.price_subtotal - total_cost) / total_cost

            # Ensure correct markup percentage calculation
            if total_cost > 0:
                # line.markup_percent = (line.markup / total_cost) * 100  # Markup % based on cost
                line.markup_percent = line.markup * 100
            else:
                line.markup_percent = 100.0 if line.price_subtotal > 0 else 0.0  # Handle division by zero case
