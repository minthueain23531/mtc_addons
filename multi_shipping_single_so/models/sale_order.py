from odoo import api, fields, models, Command, _
from odoo.exceptions import UserError, ValidationError
from odoo.tools import float_compare
from bs4 import BeautifulSoup


class SaleOrder(models.Model):
    _inherit = 'sale.order'

    @api.depends('order_line.shipping_warehouse_id')
    def compute_term_locations(self):
        super().compute_term_locations()
        for rec in self:
            seen = set()
            rec.term_locations = ", ".join(
                [x for x in (
                    line.shipping_warehouse_id.name
                    for line in rec.order_line
                    if line.shipping_warehouse_id
                ) if not (x in seen or seen.add(x))]
)

    def action_call_shipping_note_wizard(self):
        sale_line_ids = self.order_line.filtered(lambda l: l.product_id.type == 'consu' and l.is_storable)
        for line in sale_line_ids:
            line.generate_ship_qty = 0.0
            line.select_lot_ids = None
            # sale_qty = line.product_uom._compute_quantity(line.product_uom_qty, line.sale_uom_id, rounding_method='HALF-UP') \
            #     if not line.sale_uom_id == line.product_uom else line.product_uom_qty
            line.available_generate_ship_qty = line.sale_qty - line.done_packing_qty
        return {
            "type": "ir.actions.act_window",
            "name": _("Shipping Note"),
            "res_model": "sale.order",
            "view_mode": "form",
            "res_id": self.id,
            "target": "new",
            "views": [
                (
                    self.env.ref(
                        "multi_shipping_single_so.view_generate_shipping_note_wizard"
                    ).id,
                    "form",
                )
            ],
        }

    def action_generate_shipping_note(self):
        # sale_line_ids = self.order_line.filtered(lambda l: l.generate_ship_qty > 0.0 and
        #                                                    (l.done_packing_qty+l.generate_ship_qty) <= (l.product_uom._compute_quantity(l.product_uom_qty, l.sale_uom_id, rounding_method='HALF-UP') if l.sale_uom_id != l.product_uom else l.product_uom_qty)
        #                                                    and l.shipping_warehouse_id and l.product_id.type != 'service')
        sale_line_ids = self.order_line.filtered(lambda l: l.generate_ship_qty > 0.0 and l.shipping_warehouse_id and l.product_id.type != 'service')
        if not sale_line_ids:
            raise ValidationError('Nothing Left to Generate Shipping Note.')
        # exceeding_sale_line_ids = self.order_line.filtered(lambda l: l.generate_ship_qty > 0.0 and (l.done_packing_qty+l.generate_ship_qty) > (l.product_uom._compute_quantity(l.product_uom_qty, l.sale_uom_id, rounding_method='HALF-UP') if l.sale_uom_id != l.product_uom else l.product_uom_qty))
        # exceeding_sale_line_ids = self.order_line.filtered(lambda l: l.generate_ship_qty > 0.0 and (l.done_packing_qty+l.generate_ship_qty) > l.sale_qty)
        exceeding_sale_line_ids = self.order_line.filtered(
            lambda l: l.generate_ship_qty > 0.0 and float_compare(l.done_packing_qty+l.generate_ship_qty,l.sale_qty,precision_rounding=l.sale_uom_id.rounding) > 0)

        if exceeding_sale_line_ids:
            raise UserError('You can\'t generate more than demand quantity')
        vals = {}
        wh_ids = []
        created_notes = []
        PackingLists = self.env['packing.lists']
        for i in sale_line_ids:
            if i.shipping_warehouse_id in vals:
                vals[i.shipping_warehouse_id].append(i)
            else:
                wh_ids.append(i.shipping_warehouse_id)
                vals[i.shipping_warehouse_id] = [i]

        for wh_id in wh_ids:
            lines = vals[wh_id]
            note_id = PackingLists.create({
                'type': 'delivery',
                'confirmed_date': self.order_confirm_date,
                'sale_order_id': self.id,
                'res_branch_id': self.branch_id.id,
                'car_no': self.car_no,
                'stock_reserve_ids': self.stock_reserve_ids.ids,
                'partner_id': self.partner_id.id,
                'delivery_address': self.delivery_address,
                'warehouse_id': wh_id.id,
                'picking_type_id': wh_id.out_type_id.id,
                'location_id': wh_id.lot_stock_id.id,
                'order_type': self.order_type.name,
                'order_type_id': self.order_type.id,
                'note':self.note_text,
                'sales_types_id': self.sales_types_id.id,
                'team_id': self.team_id.id,
                'industry_ids': self.industry_ids.ids,
                'packing_lists_line_ids': [
                    Command.create({
                        'product_id': line.product_id.id,
                        'uom_id': line.product_id.sale_uom_id.id if line.product_id.sale_uom_id else line.product_uom.id,
                        # 'sale_order_qty': line.sale_qty - line.done_packing_qty,  # remaining qty only
                        'sale_line_id': line.id,
                        # 'so_balance': line.sale_qty - line.done_packing_qty,  # keep balance field too
                        'packing_qty': line.generate_ship_qty,
                        'original_uom': line.sale_uom_id.id,
                        'original_qty': line.generate_ship_qty,
                        'car_no': line.car_no,
                        'sale_uom_id': line.sale_uom_id.id,
                        'sale_qty': line.sale_qty,
                        # 'reserve_lot_ids': [(6, 0, line.reserve_lot_ids.ids)],
                        'reserve_lot_ids': [(6, 0, line.select_lot_ids.ids)],
                        'available_lot_ids': [(6, 0, line.select_lot_ids.ids)],
                        'org_lot_ids': [(6, 0, line.select_lot_ids.ids)],
                        'remark': line.remark,
                        'lot_line': self.get_lot_lines(line, wh_id),
                    }) for line in lines
                ],
                # set term & condition
                # 'payment_term_id': self.payment_term_id.id,
                # 'payment_method': self.payment_method,
                # 'price_term': self.price_term,
                # 'term_locations': self.term_locations,
                # 'weighing': self.weighing,
                # 'term_delivery': self.term_delivery,
                # 'validity_date': self.validity_date,
                'loading_at': self.loading_at,
                'unloading_at': self.unloading_at,
                'tc_info': self.tc_info,
                'other_service': self.other_service,
                'contact_info': self.contact_info,
                'truck_info': self.truck_info,
                'schedule_date': self.commitment_date,
                'delivery_date': fields.Date.to_date(self.commitment_date),
            })
            created_notes.append(note_id)
        if not created_notes:
            raise ValidationError('Something was Wrong.')
        shipping_note = created_notes[0]
        return {
            'type': 'ir.actions.act_window',
            'name': _('Shipping Note'),
            'res_model': 'packing.lists',
            'res_id': shipping_note.id,
            'view_mode': 'form',
            'target': 'current',
        }

    def get_lot_lines(self, line, wh_id):
        if not line.select_lot_ids:
            return []

        vals = []

        for lot in line.select_lot_ids:
            quant = self.env['stock.quant'].search([
                ('product_id', '=', line.product_id.id),
                ('location_id', '=', wh_id.lot_stock_id.id),
                ('quantity', '>', 0.0),
                ('lot_id', '=', lot.id)
            ], limit=1)

            if quant:
                uom_id = line.product_id.sale_uom_id if line.product_id.sale_uom_id else line.product_uom
                vals.append(Command.create({
                    'location_id': wh_id.lot_stock_id.id,
                    'product_id': line.product_id.id,
                    'quant_id': quant.id,
                    'uom_id': uom_id.id,
                    'quantity': line.product_id.uom_id._compute_quantity(quant.available_quantity, uom_id, rounding_method='HALF-UP'),
                    'total_meter':quant.lot_id.total_meter,
                    'meter_pr_mt':quant.lot_id.meter_pr_mt,
                    'total_ft': quant.lot_id.total_ft,
                    'ft_per_mt': quant.lot_id.ft_per_mt,

                }))

        return vals


class SaleOrderLine(models.Model):
    _inherit = 'sale.order.line'

    shipping_warehouse_id = fields.Many2one('stock.warehouse', string="Warehouse")
    is_require_warehouse = fields.Boolean(compute='compute_is_require_warehouse')
    generate_ship_qty = fields.Float('Shipping Qty', digits='Product Unit of Measure')
    available_generate_ship_qty = fields.Float('Shipping Remaining Qty', digits='Product Unit of Measure')
    not_allow_generate_ship_qty = fields.Boolean(compute='compute_not_allow_generate_ship_qty')
    car_no = fields.Char('Car No.')

    def not_allow_generate(self):
        return self.product_id.type == 'service' or self.available_generate_ship_qty <= 0.0

    def compute_not_allow_generate_ship_qty(self):
        for rec in self:
            rec.not_allow_generate_ship_qty = rec.not_allow_generate()

    @api.onchange('product_id')
    def compute_is_require_warehouse(self):
        for rec in self:
            rec.is_require_warehouse = rec.product_id.type != 'service'

    # @api.constrains('generate_ship_qty')
    # def constrains_generate_ship_qty(self):
    #     for rec in self:
    #         if rec.generate_ship_qty > (rec.product_uom_qty - rec.done_packing_qty):
    #             raise ValidationError('Invalid Generate Quantity.')


