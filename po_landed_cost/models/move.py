from odoo import models, api, _, fields
from datetime import date
from odoo.exceptions import ValidationError



class AccountMove(models.Model):
    _inherit = "account.move"

    ref_po_id = fields.Many2one('purchase.order', string="Ref Order:", domain="[('state','=','done')]")

    def button_create_landed_costs(self):
        self.ensure_one()

        res = super(AccountMove, self).button_create_landed_costs()

        if (
            res
            and res.get('res_model') == 'stock.landed.cost'
            and res.get('res_id')
            and self.invoice_date
        ):
            landed_cost = self.env['stock.landed.cost'].browse(res['res_id'])

            if landed_cost.exists():
                landed_cost.write({
                    'date': self.invoice_date,
                })

        return res

    # def button_create_landed_costs(self):
    #     self.ensure_one()
    #     landed_costs_lines = self.line_ids.filtered(lambda line: line.is_landed_costs_line)
    #     if not self.ref_po_id or not self.ref_po_id.po_landed_cost_line or self.move_type not in ['in_invoice', 'in_refund']:
    #         return super().button_create_landed_costs()
    #     for line_id in landed_costs_lines:
    #         total_cost = sum(self.ref_po_id.po_landed_cost_line.filtered(lambda x: x.product_id == line_id.product_id).mapped('price_unit'))
    #         total_cost = self.ref_po_id.currency_id._convert(total_cost, self.currency_id, self.env.company, self.invoice_date or fields.Date.context_today(line_id))
    #         previous = self.env['stock.landed.cost'].search([('vendor_bill_id', '=', self.id)], limit=1)
    #         line_id.landed_cost_dif_amt = line_id.price_subtotal
    #         if not previous:
    #             line_id.landed_cost_dif_amt = line_id.price_subtotal - total_cost
    #
    #     landed_costs_lines = landed_costs_lines.filtered(lambda x: x.landed_cost_dif_amt != 0.0)
    #     if not landed_costs_lines:
    #         raise ValidationError('Nothing Left to Generate.')
    #
    #     sign = -1 if self.move_type in ['in_refund'] else 1
    #     landed_costs = self.env['stock.landed.cost'].with_company(self.company_id).create({
    #         'vendor_bill_id': self.id,
    #         'cost_lines': [(0, 0, {
    #             'product_id': l.product_id.id,
    #             'name': l.product_id.name,
    #             'account_id': l.product_id.product_tmpl_id.get_product_accounts()['stock_input'].id,
    #             'price_unit': sign * l.currency_id._convert(l.landed_cost_dif_amt, l.company_currency_id, l.company_id, self.invoice_date or fields.Date.context_today(l)),
    #             'split_method': l.product_id.split_method_landed_cost or 'equal',
    #         }) for l in landed_costs_lines],
    #     })
    #     action = self.env["ir.actions.actions"]._for_xml_id("stock_landed_costs.action_stock_landed_cost")
    #     return dict(action, view_mode='form', res_id=landed_costs.id, views=[(False, 'form')])
# #
#
#     def _recompute_cash_rounding_lines(self):
#         # Append For to generate landed cost line
#
#         if self.state == 'draft':
#             self._recompute_landed_cost_lines()
#         res = super(AccountMove, self)._recompute_cash_rounding_lines()
#         return res
#
#     def _recompute_landed_cost_lines(self):
#
#         # Generate Landed Cost Line to Invoice Line
#         self.ensure_one()
#         source_orders = self.line_ids.purchase_line_id.order_id
#
#         # If previous record, make clear
#         to_remove = self.invoice_line_ids.filtered(lambda x: x.custom_landed_cost)
#
#         if source_orders:
#             lines = source_orders.po_landed_cost_line.filtered(lambda x: x.account_id)
#             to_create = []
#             if lines:
#                 # Prepare Line vals to create
#                 for line in lines:
#                     vals = {
#                         'product_id': line.product_id.id,
#                         'name': line.product_id.name,
#                         'product_uom_id': line.product_id.uom_id.id,
#                         'quantity': 1.0,
#                         'price_unit': line.price_unit,
#                         'amount_currency': line.price_unit,
#                         'account_id': line.account_id.id,
#                         'partner_id': self.partner_id.id,
#                         'display_type': 'product',
#                         'currency_id': self.currency_id.id,
#                         'custom_landed_cost': True,
#                         'move_id': self.id,
#                         'is_landed_costs_line': True,
#                     }
#                     to_create.append(vals)
#
#             if to_create:
#                 self.env['account.move.line'].create(to_create)
#         if to_remove:
#             self.env['account.move.line'].browse(to_remove.ids).with_context(dynamic_unlink=True).unlink()
#         self._compute_tax_totals()


class AccountMoveLine(models.Model):
    _inherit = "account.move.line"

    custom_landed_cost = fields.Boolean('Custom Landed Cost')
    landed_cost_dif_amt = fields.Float('Different Amy')

