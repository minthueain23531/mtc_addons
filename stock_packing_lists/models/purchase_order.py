from odoo import models, fields, api, _, Command, SUPERUSER_ID
from odoo.tools.float_utils import float_is_zero, float_compare
from odoo.exceptions import ValidationError, UserError


class PurchaseOrder(models.Model):
    _inherit = "purchase.order"

    is_finish_packing_lists = fields.Boolean('Finish Packing Lists', compute='_compute_is_finish_packing_lists')
    packing_count = fields.Integer('Packing Count', compute='_compute_packing_count')
    has_subcontract = fields.Boolean(
        'Has Subcontract',
        compute='_compute_has_subcontract',
    )

    def _compute_has_subcontract(self):
        """Compute if the PO has at least one subcontract line with qty > 0 (excluding services)."""
        for order in self:
            order.has_subcontract = any(
                line.is_subcontract
                and not float_is_zero(line.product_qty, precision_rounding=line.product_uom.rounding)
                for line in order.order_line
                if line.product_id.type != 'service'
            )

    def _create_picking(self):
        if self.requisition_id.id and not self._has_subcontract_lines():
            return True
        StockPicking = self.env['stock.picking']
        for order in self.filtered(lambda po: po.state in ('purchase', 'done')):

            if any(product.type == 'consu' for product in order.order_line.product_id):
                order = order.with_company(order.company_id)
                pickings = order.picking_ids.filtered(lambda x: x.state not in ('done', 'cancel'))

                if not pickings:
                    res = order._prepare_picking()
                    picking = StockPicking.with_user(SUPERUSER_ID).create(res)
                    pickings = picking
                else:
                    picking = pickings[0]

                moves = order.order_line._create_stock_moves(picking)
                moves = moves.filtered(lambda x: x.state not in ('done', 'cancel'))._action_confirm()
                seq = 0
                for move in sorted(moves, key=lambda move: move.date):
                    seq += 5
                    move.sequence = seq
                moves._action_assign()

                forward_pickings = self.env['stock.picking']._get_impacted_pickings(moves)
                (pickings | forward_pickings).action_confirm()

                picking.message_post_with_source(
                    'mail.message_origin_link',
                    render_values={'self': picking, 'origin': order},
                    subtype_xmlid='mail.mt_note',
                )
        return True

    def _has_subcontract_lines(self):
        """Return True if at least one line is subcontract and qty > 0"""
        return any(
            l.is_subcontract and not float_is_zero(l.product_qty, precision_rounding=l.product_uom.rounding)
            for l in self.order_line
            if l.product_id.type != 'service'
        )

    def _compute_packing_count(self):
        for rec in self:
            rec.packing_count = self.env['packing.lists'].search_count([('purchase_order_id', '=', rec.id)])

    def _compute_is_finish_packing_lists(self):
        for rec in self:
            # If there are no order lines, the packing list is considered finished
            if not rec.order_line:
                rec.is_finish_packing_lists = True
                continue

            # Check if all purchase order lines have their packing quantities fulfilled
            is_finished = True

            # check all po line is service products
            service_lines = rec.order_line.filtered(lambda x: x.product_id.type == 'service')
            if len(service_lines) == len(rec.order_line):
                rec.is_finish_packing_lists = True
                break

            for purchase_line in rec.order_line:
                # Get all packing list lines for the current purchase line
                packing_lines = purchase_line.packing_lists_line_ids.filtered(
                    lambda l: l.packing_lists_id.state != 'cancel'
                )

                if not packing_lines:
                    is_finished = False
                    break

                # Calculate the total packed quantity for the purchase line
                # total_packed_qty = sum(packing_lines.mapped('packing_qty'))
                # total_packed_qty = sum(packing_lines.mapped('original_qty'))
                total_packed_qty = sum(packing_lines.mapped('ori_base_qty'))
                # if total_packed_qty < purchase_line.product_qty:
                # if total_packed_qty < purchase_line.base_qty and not purchase_line.check_is_closed():
                precision = self.env['decimal.precision'].precision_get('Product Unit of Measure')
                if float_compare(purchase_line.base_qty, total_packed_qty, precision_digits=precision) > 0 and not purchase_line.check_is_closed():
                    is_finished = False
                    break
            rec.is_finish_packing_lists = is_finished

    def _prepare_packing_lists_line_vals(self):
        line_vals = []
        for line in self.order_line:
            if line.product_id.product_tmpl_id.type == 'consu':
                line_vals.append(
                    Command.create({
                        'packing_lists_id': self.id,
                        'product_id': line.product_id.id,
                        'uom_id': line.product_uom.id,
                        'purchase_order_qty': line.product_qty,
                        'purchase_line_id': line.id,
                        # 'sec_uom': line.sec_uom,
                    })
                )
        return line_vals

    # def action_create_packing_lists(self):
    #     for rec in self:
    #         packing_lists_line_vals = rec._prepare_packing_lists_line_vals()
    #         packing_lists = self.env['packing.lists'].create({
    #             'purchase_order_id': rec.id,
    #             'type': 'receipt',
    #             'partner_id': rec.partner_id.id,
    #             'warehouse_id': rec.picking_type_id.warehouse_id.id,
    #             'location_dest_id': rec.picking_type_id.warehouse_id.lot_stock_id.id,
    #             'packing_lists_line_ids': packing_lists_line_vals
    #         })
    #
    #     return {
    #         'type': 'ir.actions.act_window',
    #         'name': _('Packing Lists'),
    #         'res_model': 'packing.lists',
    #         'res_id': packing_lists.id,
    #         'view_mode': 'form',
    #         'target': 'current',
    #     }
    def action_create_packing_lists(self):
        PackingLists = self.env['packing.lists']
        for rec in self:
            # Validation: Check if any order line has service type product
            # service_products = rec.order_line.filtered(
            #     lambda l: l.product_id.product_tmpl_id.type == 'service'
            # )
            #
            # if service_products:
            #     product_names = ', '.join(service_products.mapped('product_id.name'))
            #     raise ValidationError(
            #         _("Cannot create packing lists for service type products.\n"
            #           "Service products found: %s") % product_names
            #     )
            order_line = rec.order_line.filtered(
                lambda l: l.product_id.product_tmpl_id.type != 'service' or l.product_id.tracking
            )
            # Check if everything is already packed
            all_finished = True
            line_vals = []

            # for line in rec.order_line:
            for line in order_line:
                # if line.product_id.product_tmpl_id.type != 'consu':
                #     continue
                if not line.is_allow():
                    continue

                # Calculate total already packed qty from confirmed/done packing lists
                # packed_qty = sum(line.packing_lists_line_ids.filtered(
                #     lambda l: l.packing_lists_id.state == 'done'
                # ).mapped('packing_qty'))
                # packed_qty = sum(line.packing_lists_line_ids.filtered(
                #     lambda l: l.packing_lists_id.state == 'done'
                # ).mapped('ori_base_qty'))
                packed_qty = sum(line.packing_lists_line_ids.filtered(
                    lambda l: l.packing_lists_id.state != 'cancel'
                ).mapped('original_qty'))

                balance = line.product_qty - packed_qty
                # balance = line.base_qty - packed_qty
                if balance > 0:
                    all_finished = False
                    # convert_qty = line.product_id.uom_id._compute_quantity(balance, line.product_id.inventory_uom_id) if line.product_id.inventory_uom_id else line.product_id.uom_id._compute_quantity(balance, line.product_uom)
                    # convert_qty = line.product_id.uom_id._compute_quantity(balance, line.product_uom, rounding_method='HALF-UP')
                    convert_qty = balance
                    line_vals.append(
                        Command.create({
                            'product_id': line.product_id.id,
                            # 'uom_id': line.product_id.inventory_uom_id.id if line.product_id.inventory_uom_id else line.product_uom.id,
                            'uom_id': line.product_uom.id,
                            'purchase_order_qty': convert_qty,  # only remaining qty
                            'purchase_line_id': line.id,
                            'price_unit': line.price_unit,
                            'remark': line.remark,
                            # 'sec_uom': line.sec_uom,
                            # 'packing_qty': balance,
                            'packing_qty': convert_qty,
                            # 'original_uom': line.product_uom.id,
                            'original_uom': line.product_uom.id,
                            'original_qty': convert_qty,
                        })
                    )
            if not line_vals:
                raise ValidationError('Nothing Left to Generate.')
            if all_finished:
                # If all are finished, show existing packing lists instead
                return {
                    "type": "ir.actions.act_window",
                    "res_model": "packing.lists",
                    "domain": [('purchase_order_id', '=', rec.id)],
                    "name": _("Packing Lists"),
                    'view_mode': 'list,form',
                }

            # Otherwise create a new packing list for remaining qty
            packing_list = PackingLists.create({
                'purchase_order_id': rec.id,
                'type': 'receipt',
                'partner_id': rec.partner_id.id,
                'vendor_address': rec.vendor_address,
                'warehouse_id': rec.picking_type_id.warehouse_id.id,
                'location_dest_id': rec.picking_type_id.default_location_dest_id.id,
                'order_type': rec.order_type.name or '',
                'order_type_id': rec.order_type.id,
                'request_type': rec.request_type_ids,
                'packing_lists_line_ids': line_vals,
            })

            return {
                'type': 'ir.actions.act_window',
                'name': _('Packing Lists'),
                'res_model': 'packing.lists',
                'res_id': packing_list.id,
                'view_mode': 'form',
                'target': 'current',
            }

    def action_view_packing(self):
        result = {
            "type": "ir.actions.act_window",
            "res_model": "packing.lists",
            "domain": [('purchase_order_id', '=', self.id)],
            "name": _("Packing Lists"),
            'view_mode': 'list,form',
            "views": [
                (self.env.ref('stock_packing_lists.packing_lists_receipt_list_view').id, 'list'),
                (False, 'form'),
            ],
        }
        return result
