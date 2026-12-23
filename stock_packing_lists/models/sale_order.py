from odoo import models, fields, api, _, Command
from odoo.tools.float_utils import float_compare


class SaleOrder(models.Model):
    _inherit = "sale.order"

    is_finish_shipping_note = fields.Boolean(
        'Finish Shipping Note', compute='_compute_is_finish_shipping_note'
    )
    packing_count = fields.Integer(
        'Packing Count', compute='_compute_packing_count'
    )
    shipping_status = fields.Selection([('draft', 'InProgress'), ('done', 'Done')], compute='_compute_shipping_status')

    def _compute_shipping_status(self):
        for rec in self:
            rec.shipping_status = 'done' if rec.check_full_shipping_status() else 'draft'

    def check_full_shipping_status(self):
        return self.is_finish_shipping_note

    def _compute_packing_count(self):
        for rec in self:
            rec.packing_count = self.env['packing.lists'].search_count([
                ('sale_order_id', '=', rec.id)
            ])

    def _compute_is_finish_shipping_note(self):
        for rec in self:
            if not rec.order_line:
                rec.is_finish_shipping_note = True
                continue

            is_finished = True
            for sale_line in rec.order_line:
                packing_lines = sale_line.packing_lists_line_ids
                if not packing_lines and sale_line.product_id.product_tmpl_id.type != 'service':
                    is_finished = False
                    break

                # total_packed_qty = sum(packing_lines.mapped('packing_qty'))
                total_packed_qty = sum(packing_lines.filtered(
                    lambda l: l.packing_lists_id.state != 'cancel'
                ).mapped('ori_base_qty'))
                # if total_packed_qty < sale_line.product_uom_qty:
                precision = self.env['decimal.precision'].precision_get('Product Unit of Measure')
                # if total_packed_qty < sale_line.base_qty and not sale_line.check_is_closed():
                if float_compare(sale_line.base_qty, total_packed_qty, precision_digits=precision) > 0 and not sale_line.check_is_closed():
                    print ("Enter......")
                    is_finished = False
                    break
            rec.is_finish_shipping_note = is_finished

    def _prepare_packing_lists_line_vals(self):
        line_vals = []
        for line in self.order_line:
            if line.product_id.product_tmpl_id.type == 'consu':
                line_vals.append(
                    Command.create({
                        'product_id': line.product_id.id,
                        'uom_id': line.product_uom.id,
                        'sale_order_qty': line.product_uom_qty,
                        'sale_line_id': line.id,
                    })
                )
        return line_vals

    # def action_create_shipping_note(self):
    #     for rec in self:
    #         packing_lists_line_vals = rec._prepare_packing_lists_line_vals()
    #         shipping_note = self.env['packing.lists'].create({
    #             'type': 'delivery',  # important: distinguish from receipt
    #             'sale_order_id': rec.id,
    #             'car_no': rec.car_no,
    #             'stock_reserve_ids': rec.stock_reserve_ids.ids,
    #             'partner_id': rec.partner_id.id,
    #             'warehouse_id': rec.warehouse_id.id,
    #             'location_id': rec.warehouse_id.lot_stock_id.id,
    #             'packing_lists_line_ids': packing_lists_line_vals
    #         })
    #
    #     return {
    #         'type': 'ir.actions.act_window',
    #         'name': _('Shipping Note'),
    #         'res_model': 'packing.lists',
    #         'res_id': shipping_note.id,
    #         'view_mode': 'form',
    #         'target': 'current',
    #     }
    def action_create_shipping_note(self):
        PackingLists = self.env['packing.lists']
        for rec in self:
            all_finished = True
            line_vals = []

            for line in rec.order_line:
                if line.product_id.product_tmpl_id.type != 'consu':
                    continue

                # Already shipped qty from confirmed/done shipping notes
                shipped_qty = sum(
                    line.packing_lists_line_ids.filtered(
                        lambda l: l.packing_lists_id.state == 'done'
                    ).mapped('packing_qty')
                )

                balance = line.product_uom_qty - shipped_qty

                if balance > 0:
                    all_finished = False
                    line_vals.append(Command.create({
                        'product_id': line.product_id.id,
                        'uom_id': line.product_uom.id,
                        'sale_order_qty': balance,  # remaining qty only
                        'sale_line_id': line.id,
                        'so_balance': balance,  # keep balance field too
                        # 'sale_qty': line.sale_qty,
                        # 'sale_uom_id': line.sale_uom_id.id,
                    }))

            if all_finished:
                # If everything already shipped → open existing shipping notes
                return {
                    "type": "ir.actions.act_window",
                    "res_model": "packing.lists",
                    "domain": [('sale_order_id', '=', rec.id)],
                    "name": _("Shipping Notes"),
                    "view_mode": "list,form",
                }

            # Otherwise create new shipping note with only balance lines
            shipping_note = PackingLists.create({
                'type': 'delivery',
                'sale_order_id': rec.id,
                'car_no': rec.car_no,
                'stock_reserve_ids': rec.stock_reserve_ids.ids,
                'partner_id': rec.partner_id.id,
                'warehouse_id': rec.warehouse_id.id,
                'picking_type_id': rec.warehouse_id.out_type_id.id,
                'location_id': rec.warehouse_id.lot_stock_id.id,
                'packing_lists_line_ids': line_vals,
                'order_type': rec.order_type.id,
                'sales_types_id': rec.sales_types_id.id,
                'team_id': rec.team_id.id,
                'industry_ids': rec.industry_ids.ids,
                'res_branch_id': rec.branch_id.id,
            })

            return {
                'type': 'ir.actions.act_window',
                'name': _('Shipping Note'),
                'res_model': 'packing.lists',
                'res_id': shipping_note.id,
                'view_mode': 'form',
                'target': 'current',
            }

    def action_view_shipping(self):
        return {
            "type": "ir.actions.act_window",
            "res_model": "packing.lists",
            "domain": [('sale_order_id', '=', self.id)],
            "name": _("Packing Lists"),
            'view_mode': 'list,form',
            "views": [
                (self.env.ref('stock_packing_lists.packing_lists_delivery_list_view').id, 'list'),
                (False, 'form'),
            ],
        }
