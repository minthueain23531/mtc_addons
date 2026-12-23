from odoo import models, fields, api
import copy
from odoo.exceptions import ValidationError


class PurchaseOrderLine(models.Model):
    _inherit = "purchase.order.line"
    _rec_name = 'item_display_name'

    amount_landed_cost = fields.Float('Landed Cost')
    amount_subtotal_with_landed_cost = fields.Float('Subtotal With Landed Cost')

    item_display_name = fields.Char(
        compute='_compute_item_display_name'
    )

    @api.depends('product_id')
    def _compute_item_display_name(self):
        for line in self:
            product = line.product_id
            if product:
                code = product.default_code or ''
                name = product.name or ''
                if code:
                    line.item_display_name = f"[{code}]{name}"
                else:
                    line.item_display_name = name
            else:
                line.item_display_name = ''


class PurchaseOrder(models.Model):
    _inherit = "purchase.order"

    po_landed_cost_line = fields.One2many('po.landed.cost', 'order_id', string="PO Landed Cost Line", copy=True)
    total_landed_cost = fields.Monetary(
        string='Total With Landed Cost',
        compute='_compute_total_landed_cost',
        currency_field='currency_id',
        store=True
    )

    def _prepare_invoice(self):
        invoice_vals = super(PurchaseOrder, self)._prepare_invoice()
        invoice_vals.update({'ref_po_id': self.id,})
        # lines = self.po_landed_cost_line.filtered(lambda x: x.account_id)
        # if lines:
        #     # Prepare Line vals to create
        #     for line in lines:
        #         invoice_vals["invoice_line_ids"].append((0, 0, {
        #             'product_id': line.product_id.id,
        #             'name': line.product_id.name,
        #             'product_uom_id': line.product_id.uom_id.id,
        #             'quantity': 1.0,
        #             'price_unit': line.price_unit,
        #             'amount_currency': line.price_unit,
        #             'account_id': line.account_id.id,
        #             'partner_id': self.partner_id.id,
        #             'display_type': 'product',
        #             'currency_id': self.currency_id.id,
        #             'custom_landed_cost': True,
        #             'move_id': self.id,
        #             'is_landed_costs_line': True,
        #         })
        #     )
        return invoice_vals

    @api.depends('order_line.amount_subtotal_with_landed_cost',
                 'order_line.amount_landed_cost',
                 'amount_total')
    def _compute_total_landed_cost(self):
        for rec in self:
            # rec.total_landed_cost = rec.amount_total + sum(rec.order_line.mapped('amount_landed_cost'))
            total_landed_cost = rec.amount_total
            # for line in rec.order_line:
            #     converted_cost = self.env.company.currency_id._convert(
            #         line.amount_landed_cost,
            #         rec.currency_id,
            #         self.env.company,
            #         rec.date_order or fields.Date.context_today(rec)
            #     )
            #     # line.amount_landed_cost = converted_cost
            #     total_landed_cost += converted_cost
            # total_landed_cost = rec.order_line.mapped('amount_subtotal_with_landed_cost')
            rec.total_landed_cost = sum(rec.order_line.mapped('amount_subtotal_with_landed_cost'))

    @api.onchange('requisition_id')
    def _onchange_requisition_id(self):
        res = super(PurchaseOrder, self)._onchange_requisition_id()
        if self.requisition_id:
            self.po_landed_cost_line = [(5, 0, 0)]  # Clear current lines
            cost_lines = self.env['po.landed.cost']
            # for m in self.order_line:
            #     m.product_qty = 1
            for l in self.requisition_id.landed_cost_line:
                # Copy without saving (in-memory), omit psc_id
                copy_vals = l.copy_data()[0]  # .copy_data() returns a list of dicts
                specific_id = None
                if l.pa_line_id:
                    copy_vals['ref_id'] = l.pa_line_id.id
                copy_vals.pop('order_id', None)  # Remove psc_id if exists
                new_line = self.env['po.landed.cost'].new(copy_vals)
                cost_lines += new_line

            self.po_landed_cost_line = cost_lines
            self.compute_landed_cost()
        return res


    def get_po_lines(self):
        self.ensure_one()
        lines = []

        for line in self.order_line:
            if line.product_id.cost_method not in ('fifo', 'average') or not line.product_qty:
                continue
            qty = line.product_uom._compute_quantity(line.product_qty, line.product_id.uom_id, rounding_method='HALF-UP')
            vals = {
                'product_id': line.product_id.id,
                'quantity': qty,
                'weight': line.product_id.weight * qty,
                'volume': line.product_id.volume * qty,
                'line_id': line,
            }
            lines.append(vals)
        return lines


# def get_extra_landed_line(self, line_ids):
#     self.ensure_one()
#     lines = []
#
#     for line in line_ids:
#         if line.product_id.cost_method not in ('fifo', 'average') or not line.quantity:
#             continue
#         qty = line.product_uom_id._compute_quantity(line.quantity, line.product_id.uom_id)
#         vals = {
#             'product_id': line.product_id.id,
#             'quantity': qty,
#             'weight': line.product_id.weight * qty,
#             'volume': line.product_id.volume * qty,
#             'line_id': line,
#             'purchase_line_id': line.purchase_line_id,
#         }
#         lines.append(vals)
#     return lines
#
# def _prepare_landed_cost_line(self, line_ids):
#     total_qty = 0.0
#     total_cost = 0.0
#     total_weight = 0.0
#     total_volume = 0.0
#     total_line = 0.0
#     result = []
#     if line_ids:
#         if line_ids[0].move_id.move_type in ['in_invoice']:
#             extra_lines = self.get_extra_landed_line(line_ids)
#             for line in extra_lines:
#                 total_qty += line.get('quantity', 0.0)
#                 total_weight += line.get('weight', 0.0)
#                 total_volume += line.get('volume', 0.0)
#                 total_line += 1
#             po_landed_line = self.po_landed_cost_line
#             value = per_unit = 0.0
#             for line in po_landed_line:
#                 for val in extra_lines:
#                     if not line.order_line_id:
#                         if line.split_method == 'by_quantity' and total_qty:
#                             per_unit = (line.price_unit / total_qty)
#                             value = val['quantity'] * per_unit
#                         elif line.split_method == 'by_weight' and total_weight:
#                             per_unit = (line.price_unit / total_weight)
#                             value = val['weight'] * per_unit
#                         elif line.split_method == 'by_volume' and total_volume:
#                             per_unit = (line.price_unit / total_volume)
#                             value = val['volume'] * per_unit
#                         elif line.split_method == 'equal':
#                             value = (line.price_unit / total_line)
#                         val.update({'value': value})
#                     else:
#                         if val['purchase_line_id'] == line.order_line_id:
#                             val.update({'value': line.price_unit})
#                 cpy_lines = [dict(item) for item in extra_lines]
#                 result.append({line: cpy_lines})
#     return result

    def compute_landed_cost(self):
        if self.state == 'cancel':
            raise ValidationError('Invalid State to Compute.')
        total_qty = 0.0
        total_cost = 0.0
        total_weight = 0.0
        total_volume = 0.0
        total_line = 0.0
        all_val_line_values = self.get_po_lines()
        for val_line_values in all_val_line_values:
            total_qty += val_line_values.get('quantity', 0.0)
            total_weight += val_line_values.get('weight', 0.0)
            total_volume += val_line_values.get('volume', 0.0)
            total_line += 1
        po_landed_line = self.po_landed_cost_line

        # reset landed cost
        for reset in self.order_line:
            reset.amount_landed_cost = 0.0
            reset.amount_subtotal_with_landed_cost = 0.0

        value = per_unit = 0.0
        for line in po_landed_line:
            for val in all_val_line_values:
                if not line.order_line_id:
                    if line.split_method == 'by_quantity' and total_qty:
                        per_unit = (line.price_unit / total_qty)
                        value = val['quantity'] * per_unit
                    elif line.split_method == 'by_weight' and total_weight:
                        per_unit = (line.price_unit / total_weight)
                        value = val['weight'] * per_unit
                    elif line.split_method == 'by_volume' and total_volume:
                        per_unit = (line.price_unit / total_volume)
                        value = val['volume'] * per_unit
                    elif line.split_method == 'equal':
                        value = (line.price_unit / total_line)
                    val['line_id'].amount_landed_cost += value
                    # line = val['line_id']
                    company_currency = self.env.company.currency_id
                    po_currency = self.currency_id
                    convert_date = self.date_order or fields.Date.context_today(self)
                    converted_landed_cost = company_currency._convert(
                        val['line_id'].amount_landed_cost,
                        po_currency,
                        self.env.company,
                        convert_date
                    )
                    val['line_id'].amount_subtotal_with_landed_cost = val['line_id'].price_subtotal + converted_landed_cost
                    # val['line_id'].amount_subtotal_with_landed_cost = val['line_id'].price_subtotal + val[
                    #     'line_id'].amount_landed_cost
                else:
                    # if val['line_id'] == line.order_line_id:
                    #     line.order_line_id.amount_landed_cost += line.price_unit
                    #     line.order_line_id.amount_subtotal_with_landed_cost = line.order_line_id.price_subtotal + line.order_line_id.amount_landed_cost
                    if val['line_id'] == line.order_line_id:
                        company_currency = self.env.company.currency_id
                        po_currency = line.order_line_id.currency_id
                        convert_date = self.date_order or fields.Date.context_today(self)
                        converted_cost = company_currency._convert(
                            line.price_unit,
                            po_currency,
                            self.env.company,
                            convert_date
                        )
                        line.order_line_id.amount_landed_cost += converted_cost
                        line.order_line_id.amount_subtotal_with_landed_cost = (
                                line.order_line_id.price_subtotal
                                + line.order_line_id.amount_landed_cost
                        )
