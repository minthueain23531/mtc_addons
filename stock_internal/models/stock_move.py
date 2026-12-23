from odoo import models, fields, api, _
from odoo.exceptions import ValidationError,UserError
from odoo.tools.float_utils import float_compare


class StockMove(models.Model):
    _inherit = 'stock.move'

    coil_no = fields.Char(string="Coil No")
    product_description = fields.Char(string="Product Description")
    color = fields.Char(string="Color")
    size = fields.Char(string="Size")
    net_weight = fields.Float(string="Net Weight")
    gross_weight = fields.Float(string="Gross Weight")
    length = fields.Float(string="Length")
    m_ton = fields.Float(string="M/TON")
    qty = fields.Float(string="Packing Qty", digits='Product Unit of Measure')
    kgs_m = fields.Float(string="KGS/M")
    coil = fields.Float(string="COIL")
    tc_qty = fields.Float(string="TC Qty", digits='Product Unit of Measure')

    # To Define unit cost. it was coming from inventory adjustment
    custom_unit_cost = fields.Float('Custom Unit Cost')

    use_transportation_charges = fields.Boolean(
        string='Use Transportation Charges',
        compute='_compute_use_transportation_charges'
    )
    product_id = fields.Many2one(
        'product.product', 'Product',
        check_company=True,
        domain="[('type', 'in', ['consu', 'service'])]", index=True, required=True)
    product_code = fields.Char(
        string="Product Code",
        related='product_id.default_code',
        store=True
    )
    sec_uom = fields.Float(string='Secondary UOM', digits='Product Unit of Measure')
    base_uom = fields.Char('Base UOM', store=True)
    check_lot_done = fields.Boolean()
    remark=fields.Char(string='Remark')

    @api.onchange('move_line_ids')
    def set_check_lot_done(self):
        self.check_lot_done = True

    def _get_product_carry_fields(self, product):
        def get_value(*field_names, default=False):
            for field_name in field_names:
                if field_name not in product._fields:
                    continue
                value = product[field_name]
                if hasattr(value, 'display_name'):
                    return value.display_name
                return value
            return default

        return {
            'product_description': product.name or product.display_name,
            'color': get_value('product_color', 'color'),
            'size': get_value('size'),
            'net_weight': get_value('net_weight', 'weight', default=0.0),
            'gross_weight': get_value('gross_weight', 'net_weight', 'weight', default=0.0),
            'length': get_value('length', default=0.0),
            'm_ton': get_value('m_ton', default=0.0),
            'kgs_m': get_value('kgs_m', default=0.0),
            'coil': get_value('coil', default=0.0),
        }

    def _update_product_carry_vals(self, vals, product, force=False):
        product_values = self._get_product_carry_fields(product)
        for field_name, value in product_values.items():
            if force or vals.get(field_name) in (None, False, ''):
                vals[field_name] = value
        return vals

    def _carry_product_fields_to_moves(self, force=False):
        for move in self.filtered('product_id'):
            vals = {}
            move._update_product_carry_vals(vals, move.product_id, force=force)
            if not force:
                vals = {
                    field_name: value
                    for field_name, value in vals.items()
                    if move[field_name] in (None, False, '')
                }
            if vals:
                move.write(vals)

    @api.onchange('product_id')
    def _onchange_product_id_carry_fields(self):
        for move in self:
            if move.product_id:
                move.update(move._get_product_carry_fields(move.product_id))

    # @api.constrains('quantity', 'product_uom')
    # def _check_insufficient_stock(self):
    #     for move in self:
    #         if move.product_id.type != 'consu' or move.location_id.usage not in ['internal'] or move.state in ['done', 'cancel']:
    #             continue
    #         available_qty = 0.0
    #         if not move.lot_ids:
    #             available_qty = self.env['stock.quant']._get_available_quantity(
    #                 move.product_id,
    #                 move.location_id,
    #             )
    #         else:
    #             for lot in move.lot_ids:
    #                 available_qty = self.env['stock.quant']._get_available_quantity(
    #                     move.product_id,
    #                     move.location_id,
    #                     lot_id=lot
    #                 )
    #
    #         if move.product_uom_qty > 0.0:
    #             usage_qty = move.product_uom._compute_quantity(move.product_uom_qty, move.product_id.uom_id, rounding_method='HALF-UP')
    #         if move.quantity > 0.0:
    #             usage_qty = move.product_uom._compute_quantity(move.quantity, move.product_id.uom_id, rounding_method='HALF-UP')
    #         if usage_qty > available_qty:
    #             raise ValidationError(_(
    #                 "Insufficient stock for %s\nAvailable: %s, Required: %s"
    #             ) % (
    #                 move.product_id.display_name,
    #                 available_qty,
    #                 usage_qty
    #             ))


    def check_stock_balance_qty(self):
        for rec in self:
            if rec.location_id.usage not in ['customer', 'supplier']:
                balance_qty = rec.product_id.get_stock_balance_qty(
                    rec.location_id.id,
                    lot_ids=rec.lot_ids,
                    package_id=rec.package_level_id.package_id.id,
                    owner_id=rec.partner_id.id,
                    to_uom=rec.product_uom.id,
                )
                if rec.quantity > balance_qty:
                    precision = 5  # or dynamic precision
                    balance_str = f"{balance_qty:.{precision}f}"
                    product_name = rec.product_id.name
                    # raise ValidationError(
                    #     f"Nothing Left to Delivery. Remaining Balance is {balance_str} for {product_name}"
                    # )


    # def qty_unit_convertor(self, field):
    #     if self.product_id and self.product_uom and self.product_id.allow_uom_ids and len(
    #             self.product_id.allow_uom_ids) == 2:
    #         if self.product_uom:
    #             sec_uom_uom_id = self.product_id.allow_uom_ids - self.product_uom
    #             if sec_uom_uom_id and len(sec_uom_uom_id) == 1:
    #                 if field == 'sec_uom':
    #                     self.quantity = sec_uom_uom_id._compute_quantity(self.sec_uom, self.product_uom,
    #                                                                         rounding_method='HALF-UP')
    #                 elif field == 'quantity':
    #                     self.sec_uom = self.product_uom._compute_quantity(self.quantity, sec_uom_uom_id,
    #                                                                       rounding_method='HALF-UP')
    #
    # @api.onchange('quantity')
    # def qty_unit_convertor_quantity(self):
    #     for rec in self:
    #         rec.qty_unit_convertor('quantity')
    #
    # @api.onchange('sec_uom')
    # def qty_unit_convertor_sec_uom(self):
    #     for rec in self:
    #         rec.qty_unit_convertor('sec_uom')

    def copy_data(self, default=None):
        default = dict(default or {})
        default.setdefault('tc_qty', 0.0)
        return super(StockMove, self).copy_data(default)

    @api.depends('picking_type_id.use_transportation_charges')
    def _compute_use_transportation_charges(self):
        for record in self:
            record.use_transportation_charges = bool(record.picking_id.picking_type_id.use_transportation_charges)

    def _create_in_svl(self, forced_quantity=None):
        # Update Cost Per unit for incoming svl
        rec = super(StockMove, self)._create_in_svl(forced_quantity=forced_quantity)
        for res in rec:
            if res.stock_move_id and res.stock_move_id.custom_unit_cost > 0.0:
                res.unit_cost = res.stock_move_id.custom_unit_cost
                res.value = res.unit_cost * res.quantity
                res.remaining_value = res.unit_cost * res.quantity
        return rec

    # def _create_out_svl(self, forced_quantity=None):
    #     # Update Cost Per unit for outgoing svl
    #     rec = super(StockMove, self)._create_out_svl(forced_quantity=forced_quantity)
    #     for res in rec:
    #         if res.stock_move_id and res.stock_move_id.custom_unit_cost > 0.0:
    #             res.unit_cost = res.stock_move_id.custom_unit_cost
    #             res.value = res.unit_cost * res.quantity
    #             # res.remaining_value = res.unit_cost * res.quantity
    #             # Outgoing valuation layers are already fully consumed.
    #             # Only incoming layers can carry a remaining value.
    #             res.remaining_value = 0.0
    #     return rec
    def _create_out_svl(self, forced_quantity=None):
        rec = super(StockMove, self)._create_out_svl(forced_quantity=forced_quantity)
        price_precision = self.env['decimal.precision'].precision_get('Product Price')
        for res in rec:
            custom_cost = res.stock_move_id.custom_unit_cost
            if custom_cost > 0.0 and float_compare(
                custom_cost, res.unit_cost, precision_digits=price_precision
            ) != 0:
                # Keep Odoo's rounding adjustment when the cost is unchanged.
                currency = res.company_id.currency_id
                res.unit_cost = custom_cost
                res.value = currency.round(custom_cost * res.quantity)
                # Only stock still awaiting valuation has a remaining value.
                res.remaining_value = currency.round(custom_cost * res.remaining_qty)
        return rec

    @api.constrains('tc_qty', 'product_uom_qty', 'quantity')
    def _check_tc_qty(self):
        for move in self:
            if (
                    move.picking_id.use_transportation_charges
                    and move.tc_qty > move.product_uom_qty
            ):

                raise ValidationError(
                    "TC Qty (%s) cannot be greater than the Demand Quantity (%s) for product %s."
                    % (move.tc_qty, move.product_uom_qty, move.product_id.display_name)
                )
            elif move.quantity > 0.0:
                if (
                        move.picking_id.use_transportation_charges
                        and round(move.tc_qty, 5) > round(move.quantity, 5)
                ):
                    raise ValidationError(
                        "TC Qty (%s) cannot be greater than the Quantity (%s) for product %s."
                        % (move.tc_qty, move.quantity, move.product_id.display_name)
                    )

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            product_id = vals.get('product_id')
            if not product_id:
                continue
            product = self.env['product.product'].browse(product_id)
            self._update_product_carry_vals(vals, product)

        moves = super().create(vals_list)

        for move in moves:
            # if move.picking_type_id.code != 'internal':
            move.tc_qty = move.product_uom_qty

        return moves

    def write(self, vals):
        if vals.get('product_id'):
            product = self.env['product.product'].browse(vals['product_id'])
            self._update_product_carry_vals(vals, product, force=True)
        return super().write(vals)

    def _action_confirm(self, merge=True, merge_into=False):
        moves = super()._action_confirm(merge=merge, merge_into=merge_into)
        moves._carry_product_fields_to_moves()
        return moves

    def _action_assign(self, force_qty=False):

        internal_moves = self.filtered(
            lambda move: move.picking_type_id.code == 'internal'
        )

        service_subcontract_returns = internal_moves.filtered(
            lambda move: (
                move.picking_id.return_id
                and (
                    getattr(
                        move.picking_id.request_type_id,
                        'is_service_sub_con',
                        False,
                    )
                    or getattr(
                        move.picking_id.return_id.request_type_id,
                        'is_service_sub_con',
                        False,
                    )
                )
            )
        )

        # Check availability only when Check Availability is clicked
        if self.env.context.get('check_internal_availability'):

            unavailable_moves = self.env['stock.move']

            for move in internal_moves - service_subcontract_returns:
                available_qty = self.env['stock.quant']._get_available_quantity(
                    move.product_id,
                    move.location_id,
                )

                if float_compare(
                    available_qty,
                    move.product_qty,
                    precision_rounding=move.product_id.uom_id.rounding,
                ) < 0:
                    unavailable_moves |= move

            if unavailable_moves:
                raise UserError(_(
                    "Not Available!\n\n%s"
                ) % '\n'.join(
                    "%s\nRequired Quantity: %s\nAvailable Quantity: %s" % (
                        move.product_id.display_name,
                        move.product_qty,
                        self.env['stock.quant']._get_available_quantity(
                            move.product_id,
                            move.location_id,
                        ),
                    )
                    for move in unavailable_moves
                ))

        # Do not automatically reserve subcontracting moves and warehouse transfer lot products
        # subcontracting_moves = internal_moves.filtered(
        #     lambda move: move.location_dest_id.is_subcontracting_location
        # )
        # moves_to_assign = self - subcontracting_moves
        def requires_manual_reservation(move):
            if move.location_dest_id.is_subcontracting_location:
                return True
            request_type = getattr(move.picking_id, 'request_type_id', False)
            return (
                    move.product_id.tracking == 'lot'
                    and request_type
                    and request_type.is_warehouse_transfer
                    and not request_type.is_service_sub_con
                    and not request_type.is_production_sub_con
            )

        manual_reservation_moves = internal_moves.filtered(requires_manual_reservation)
        moves_to_assign = self - manual_reservation_moves

        return super(StockMove, moves_to_assign)._action_assign(
            force_qty=force_qty
        )
