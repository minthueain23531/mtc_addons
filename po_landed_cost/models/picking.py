from odoo import models, fields, api, _
from odoo.exceptions import ValidationError, UserError


class StockPicking(models.Model):
    _inherit = 'stock.picking'

    def get_out_landed_qty(self, order_line_id):
        qty = 0.0
        if order_line_id:
            line_ids = self.move_ids_without_package.filtered(lambda x: x.product_id == order_line_id.product_id)
            for line in line_ids:
                qty += line.product_uom._compute_quantity(line.quantity, order_line_id.product_uom, rounding_method='HALF-UP')
        return qty

    def button_validate(self):
        res = super(StockPicking, self).button_validate()
        if self and self.state == 'done' and self.picking_type_id.code == 'incoming':
            line_ids = self.move_ids_without_package.filtered(lambda x: x.purchase_line_id).purchase_line_id
            if line_ids:
                order_id = line_ids[0].order_id
                if order_id and line_ids:
                    cost_line_ids = self.env['po.landed.cost']
                    for line in line_ids:
                        cost_line_ids += order_id.po_landed_cost_line.filtered(lambda x: x.order_line_id == line)
                    cost_line_ids = order_id.po_landed_cost_line
                    if cost_line_ids:
                        cost_line_ids = cost_line_ids.sorted(key=lambda r: r.order_line_id.id)
                        landed_cost_id = self.env['stock.landed.cost'].create({
                                'date': self.scheduled_date,
                                'target_model': 'picking',
                                'direct_po_id': order_id[0].id,
                                'picking_ids': [(6, 0, [self.id])],
                                'cost_lines': [(0, 0, {
                                    'product_id': i.product_id.id,
                                    'name': i.name,
                                    'account_id': i.account_id.id,
                                    'split_method': i.split_method,
                                    'po_landed_cost_id': i.id,
                                    'price_unit': (i.price_unit/i.order_line_id.product_qty) * self.get_out_landed_qty(i.order_line_id) if i.order_line_id and i.split_method == 'by_quantity' else i.price_unit,
                                }) for i in cost_line_ids],
                            })
                        if landed_cost_id:
                            landed_cost_id.compute_landed_cost()
                            landed_cost_id.button_validate()
                            landed_cost_id.message_post(body=f"Ref Direct PO : {order_id[0].name}")
                            notification = {
                                'type': 'ir.actions.client',
                                'tag': 'display_notification',
                                'params': {
                                    'title': _('Success'),
                                    'type': 'success',
                                    'message': _(landed_cost_id.name + ' Landed Cost Created.'),
                                    'sticky': False,
                                    'next': {'type': 'ir.actions.act_window_close'},
                                }
                            }

                            return notification
        return res
