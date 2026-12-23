# -*- coding: utf-8 -*-
from odoo import models, fields, api, _, Command
from odoo.exceptions import ValidationError, UserError
from datetime import date, datetime, timedelta
from odoo.tools import float_compare


class PackingLists(models.Model):
    _name = 'packing.lists'
    _description = 'Packing Lists'
    _inherit = ['mail.thread', 'report.helper.mixin', 'mail.activity.mixin']
    _order = 'date desc, name desc'

    def _default_picking_type_id(self):
        # Detect type from context or record type
        rec_type = self.env.context.get('default_type') or self.type
        if rec_type == 'receipt':
            picking_type_code = 'incoming'
        elif rec_type == 'delivery':
            picking_type_code = 'outgoing'
        else:
            picking_type_code = 'internal'

        picking_type = self.env['stock.picking.type'].search([
            ('code', '=', picking_type_code),
            ('company_id', '=', self.env.company.id),
        ], limit=1)

        return picking_type.id if picking_type else False

    name = fields.Char(string="Packing List Number", default=lambda self: _('New'))
    type = fields.Selection([
        ('receipt', 'Receipt'),
        ('delivery', 'Delivery'),
    ], string='Packing Type', required=True, tracking=True)

    # Partner: vendor for receipts, customer for deliveries
    partner_id = fields.Many2one('res.partner', string='Partner', readonly=True, tracking=True)

    date = fields.Date(string='Date', default=fields.Date.today, required=True)
    schedule_date = fields.Datetime(string='Schedule Date')

    # References: either purchase or sale, depending on type
    purchase_order_id = fields.Many2one('purchase.order', string='Purchase Reference',
                                        domain="[('partner_id','=',partner_id)]", store=True, readonly=True)
    purchase_sequence_type_id = fields.Many2one('purchase.sequence.type', string="Purchase Sequence Type")

    sale_order_id = fields.Many2one('sale.order', string='Sale Reference',
                                    domain="[('partner_id','=',partner_id)]", store=True, readonly=True)

    packing_lists_line_ids = fields.One2many('packing.lists.line', 'packing_lists_id', string='Items')
    company_id = fields.Many2one('res.company', string='Company', default=lambda self: self.env.company)
    warehouse_id = fields.Many2one(
        'stock.warehouse', string="Warehouse",
        related='picking_type_id.warehouse_id', store=True, readonly=True
    )
    # Source location (for delivery typically warehouse stock; for receipt comes from picking type default)
    location_id = fields.Many2one('stock.location', string="Source Location", store=True,
                                  domain="[('usage', '=', 'internal')]")
    # Destination (for receipt often warehouse stock; for delivery partner location)
    location_dest_id = fields.Many2one('stock.location', string="Destination Location", store=True,
                                       domain="[('usage', '=', 'internal')]")

    picking_state = fields.Selection([
        ('draft', 'Draft'),
        ('partial', 'Partial'),
        ('full', 'Fully')],
        string='Received Status', compute='_compute_picking_state', store=True, tracking=True)

    receipt_state = fields.Selection([
        ('draft', 'Draft'),
        ('partial', 'Partial'),
        ('full', 'Fully')],
        string='Receipt/Delivery Status', compute='_compute_receipt_state', store=True, tracking=True)
    delivery_state = fields.Selection([
        ('draft', 'Draft'),
        ('partial', 'Partial'),
        ('full', 'Fully')],
        string='Delivery Status', compute='_compute_delivery_state', store=True, tracking=True)
    state = fields.Selection([
        ('draft', 'Draft'),
        ('confirm', 'Confirm'),
        ('done', 'Done'),
        ('cancel', 'Cancelled')],
        string='Status', default='draft', tracking=True)

    picking_type_id = fields.Many2one(
        'stock.picking.type',
        string='Operation Type',
        domain=lambda self: [('code', '=', 'outgoing')]  # default, will be overridden by context
    )

    use_transportation_charges = fields.Boolean(
        string='Use Transportation Charges',
        compute='_compute_use_transportation_charges'
    )
    picking_count = fields.Integer(string='Pickings', compute='_compute_picking_count')
    delivery_count = fields.Integer(string='Pickings', compute='_compute_picking_count')
    picking_ids = fields.One2many(
        'stock.picking',
        'packing_lists_id',
        string='Pickings',
        readonly=True,
    )
    shipping_temp_count = fields.Integer(string='Pickings', compute='_compute_shipping_temp_count')
    # optional convenience field (single linked purchase/sale line selection in UI)
    purchase_line_id = fields.Many2one('purchase.order.line')
    sale_line_id = fields.Many2one('sale.order.line')
    car_no = fields.Char(string="Car No")
    stock_reserve_ids = fields.Many2many('stock.reserve', string="Reserves", copy=False)
    vendor_address = fields.Char(string="Vendor Address")
    contact_id = fields.Many2one(
        'res.partner',
        string='Contact Person',
        domain="[('parent_id', '=', partner_id)]",
        context={'default_parent_id': partner_id, 'default_type': 'contact'},
        tracking=True
    )

    payment_method = fields.Selection([("cash", "Cash"),
                                       ("credit", "Credit")], string='Payment Method', compute='compute_term_values',
                                      store=True)
    price_term = fields.Char(string='Price Term')
    weighing = fields.Char(string='Weighing')
    term_locations = fields.Char(string="Stock Location", compute='compute_term_locations', store=True)
    term_delivery = fields.Char('Term Delivery')
    payment_term_id = fields.Many2one('account.payment.term', string="Payment Term")
    validity_date = fields.Date(string="Validity")

    loading_at = fields.Char(string="loading at")
    unloading_at = fields.Char(string="Unloading to")
    tc_info = fields.Char(string="TC")
    other_service = fields.Char(string="Other Service")
    contact_info = fields.Char(string="Contact Info")
    truck_info = fields.Char(string="Truck Info")
    delivery_date = fields.Date('Delivery Date')
    order_type = fields.Char(string="Order Type")
    order_type_id = fields.Many2one('order.type', string="Order Type")
    request_type = fields.Char(string="Request Type")
    delivery_address = fields.Char(string="Address")
    sales_types_id = fields.Many2one('sales.types', string='Sales Types')
    industry_ids = fields.Many2many(
        'res.partner.industry',
        string="Industry")
    team_id = fields.Many2one('crm.team', string='Sale Teams')
    backup_data_ref = fields.Char(string="Back Data Ref", tracking=True)
    confirmed_date = fields.Date(string="Order Confirmed Date")
    skip_backorder = fields.Boolean('Skip Back Order ?')
    source_remaining_id = fields.Many2one(
        'packing.lists',
        string='Source Packing List/Shipping Note',
        copy=False,
        readonly=True,
    )
    remaining_document_ids = fields.One2many(
        'packing.lists',
        'source_remaining_id',
        string='Remaining Packing Lists/Shipping Notes',
        copy=False,
        readonly=True,
    )
    can_create_remaining_document = fields.Boolean(
        compute='_compute_can_create_remaining_document',
    )
    to_skip_remaining_balance = fields.Boolean(string="To Skip Remaining Balance")
    is_shipping_cancel = fields.Boolean(string="Is Shipping Cancel", compute='_compute_is_shipping_cancel', store=True)

    # old logic
    # @api.depends('picking_ids', 'packing_lists_line_ids', 'packing_lists_line_ids.actual_done_qty')
    # def _compute_is_shipping_cancel(self):
    #     for rec in self:
    #         has_picking = bool(rec.picking_ids)
    #         is_all_cancel_picking = has_picking and all(
    #             picking.state == 'cancel'
    #             for picking in rec.picking_ids
    #         )
    #         is_all_draft_picking = has_picking and all(
    #             picking.state in ('draft', 'assigned')
    #             for picking in rec.picking_ids
    #         )
    #         is_all_done_actual_qty = has_picking and all(pack_line.actual_done_qty == pack_line.packing_qty for pack_line in rec.packing_lists_line_ids)
    #         if (not has_picking or is_all_cancel_picking or not is_all_done_actual_qty) and not is_all_draft_picking:
    #             rec.is_shipping_cancel = True
    #         else:
    #             rec.is_shipping_cancel = False

    @api.depends(
        'state',
        'picking_ids',
        'picking_ids.state',
        'packing_lists_line_ids',
        'packing_lists_line_ids.actual_done_qty'
    )
    def _compute_is_shipping_cancel(self):
        for rec in self:
            if rec.state == 'draft':
                rec.is_shipping_cancel = True
                continue

            if not rec.picking_ids:
                rec.is_shipping_cancel = False
                continue

            has_draft_picking = any(
                picking.state in ('ready', 'assigned')
                for picking in rec.picking_ids
            )

            if has_draft_picking:
                rec.is_shipping_cancel = False
                continue

            rec.is_shipping_cancel = all(
                line.actual_done_qty <= 0
                for line in rec.packing_lists_line_ids
            )


    def action_shipping_note_cancel(self):
        for rec in self:
            rec.write({'state': 'cancel'})
        return True

    @api.depends('warehouse_id')
    def compute_term_locations(self):
        for rec in self:
            rec.term_locations = rec.warehouse_id.name

    @api.depends('payment_term_id')
    def compute_term_values(self):
        for rec in self:
            payment_method = 'credit'
            if rec.payment_term_id:
                if rec.payment_term_id.name == 'Immediate Payment':
                    payment_method = 'cash'
            rec.payment_method = payment_method

    # ---------------------------------------------------------
    # Basic compute / onchange helpers
    # ---------------------------------------------------------
    @api.onchange('picking_type_id')
    def onchange_picking_type(self):
        for rec in self:
            if rec.type == 'delivery':
                rec.location_id = rec.picking_type_id.default_location_src_id.id
            elif rec.type == 'receipt':
                rec.location_dest_id = rec.picking_type_id.default_location_dest_id.id

    @api.onchange('location_id', 'location_dest_id', 'type')
    def _onchange_location_and_type(self):
        """Auto fill picking type and warehouse based on type + locations"""
        for rec in self:
            picking_type, warehouse = rec._find_picking_type_and_warehouse(
                rec.type,
                rec.location_id.id,
                rec.location_dest_id.id,
                rec.company_id.id,
            )
            rec.picking_type_id = picking_type
            rec.warehouse_id = warehouse

    def _find_picking_type_and_warehouse(self, list_type, location_id=False, location_dest_id=False, company_id=False):
        self.ensure_one()
        company_id = company_id or self.env.company.id
        StockPickingType = self.env['stock.picking.type']

        if list_type == 'delivery' and location_id:
            picking_type = StockPickingType.search([
                ('code', '=', 'outgoing'),
                ('warehouse_id.lot_stock_id', '=', location_id),
                ('company_id', '=', company_id),
            ], limit=1)
            return picking_type.id if picking_type else False, picking_type.warehouse_id.id if picking_type else False

        if list_type == 'receipt' and location_dest_id:
            picking_type = StockPickingType.search([
                ('code', '=', 'incoming'),
                ('warehouse_id.lot_stock_id', '=', location_dest_id),
                ('company_id', '=', company_id),
            ], limit=1)
            return picking_type.id if picking_type else False, picking_type.warehouse_id.id if picking_type else False

        if list_type == 'receipt':
            picking_type = StockPickingType.search([
                ('code', '=', 'incoming'),
                ('company_id', '=', company_id),
            ], limit=1)
        elif list_type == 'delivery':
            picking_type = StockPickingType.search([
                ('code', '=', 'outgoing'),
                ('company_id', '=', company_id),
            ], limit=1)
        else:
            picking_type = StockPickingType.search([
                ('code', '=', 'internal'),
                ('company_id', '=', company_id),
            ], limit=1)
        return picking_type.id if picking_type else False, picking_type.warehouse_id.id if picking_type else False

    @api.depends('picking_type_id.use_transportation_charges')
    def _compute_use_transportation_charges(self):
        for record in self:
            record.use_transportation_charges = bool(
                record.picking_type_id and record.picking_type_id.use_transportation_charges)

    def _compute_picking_count(self):
        for rec in self:
            pickings = self.env['stock.picking'].search([('packing_lists_id', '=', rec.id)])
            rec.picking_count = len(pickings.filtered(lambda p: p.picking_type_code == 'incoming'))  # Receipts
            rec.delivery_count = len(pickings.filtered(lambda p: p.picking_type_code == 'outgoing'))  # Deliveries

    def _compute_shipping_temp_count(self):
        for rec in self:
            shippings = self.env['order.tempo'].search([('packing_list_id', '=', rec.id)])
            rec.shipping_temp_count = len(shippings)

    @api.onchange('partner_id')
    def _onchange_partner_id(self):
        """Auto-fill the contact person when partner changes."""
        for record in self:
            record.contact_id = False
            if record.partner_id:
                contact = record.partner_id.child_ids.filtered(lambda c: c.type == 'contact')
                if contact:
                    record.contact_id = contact[0]

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            # Assign sequence name if missing or 'New'
            if not vals.get('name') or vals['name'] == _('New'):
                if vals.get('type') == 'delivery':
                    seq_code = 'shipping.note'
                else:
                    seq_code = 'packing.lists'
                vals['name'] = self.env['ir.sequence'].next_by_code(seq_code) or _('New')

            # Assign operation type and warehouse using same logic as onchange.
            if not vals.get('picking_type_id') and vals.get('type'):
                rec = self.new(vals)
                picking_type_id, warehouse_id = rec._find_picking_type_and_warehouse(
                    vals.get('type'),
                    vals.get('location_id'),
                    vals.get('location_dest_id'),
                    vals.get('company_id'),
                )
                if picking_type_id:
                    vals['picking_type_id'] = picking_type_id
                if warehouse_id:
                    vals['warehouse_id'] = warehouse_id

        # Call super with all records
        records = super(PackingLists, self).create(vals_list)
        return records

    def write(self, vals):
        if 'schedule_date' in vals:
            for rec in self:
                if rec.state == 'done':
                    raise UserError(
                        _("You cannot modify the Schedule Date once the document is Done.")
                    )

        res = super().write(vals)

        for rec in self:
            if any(field in vals for field in ['type', 'location_id', 'location_dest_id']):
                picking_type_id, warehouse_id = rec._find_picking_type_and_warehouse(
                    rec.type,
                    rec.location_id.id,
                    rec.location_dest_id.id,
                    rec.company_id.id,
                )
                if picking_type_id:
                    rec.picking_type_id = picking_type_id
                if warehouse_id:
                    rec.warehouse_id = warehouse_id

        return res

    # ---------------------------------------------------------
    # Compute packing / receipt state across lines
    # ---------------------------------------------------------
    @api.depends('packing_lists_line_ids', 'picking_state', 'state', 'packing_lists_line_ids.delivered_qty',
                 'packing_lists_line_ids.receipted_qty')
    def _compute_picking_state(self):
        for rec in self:
            lines = rec.packing_lists_line_ids
            if not lines:
                rec.picking_state = 'draft'
                continue
            if rec.type == 'receipt':
                rec.picking_state = 'full' if rec.picking_count > 0.0 else 'draft'
            elif rec.type == 'delivery':
                rec.picking_state = 'full' if rec.delivery_count > 0.0 else 'draft'

            # Determine order total and packed total depending on type
            # if rec.type == 'receipt':
            #     total_order_qty = sum(line.purchase_order_qty or 0.0 for line in lines)
            # else:
            #     total_order_qty = sum(line.sale_order_qty or 0.0 for line in lines)
            #
            # total_packed_qty = sum(line.packing_qty or 0.0 for line in lines)
            #
            # if total_packed_qty <= 0:
            #     rec.picking_state = 'draft'
            # elif total_packed_qty >= total_order_qty and total_order_qty > 0:
            #     rec.picking_state = 'full'
            # else:
            #     rec.picking_state = 'partial'

    @api.depends('packing_lists_line_ids.receipted_qty', 'packing_lists_line_ids.packing_qty')
    def _compute_receipt_state(self):
        for rec in self:
            if rec.type != 'receipt':
                rec.receipt_state = False
                continue

            lines = rec.packing_lists_line_ids
            if not lines:
                rec.receipt_state = 'draft'
                continue

            all_zero = True
            all_full = True
            # for line in lines:
            #     received = line.receipted_qty or 0.0
            #     full_qty = line.packing_qty or 0.0
            #
            #     if received <= 0:
            #         all_full = False
            #     if received < full_qty:
            #         all_full = False
            #     if received > 0:
            #         all_zero = False
            #
            # if all_zero:
            #     rec.receipt_state = 'draft'
            # elif all_full:
            #     rec.receipt_state = 'full'
            # else:
            #     rec.receipt_state = 'partial'
            rec.receipt_state = 'full' if rec.picking_count > 0.0 else 'draft'

    @api.depends('packing_lists_line_ids.delivered_qty', 'packing_lists_line_ids.packing_qty')
    def _compute_delivery_state(self):
        for rec in self:
            if rec.type != 'delivery':
                rec.delivery_state = False
                continue

            lines = rec.packing_lists_line_ids
            if not lines:
                rec.delivery_state = 'draft'
                continue

            # all_zero = True
            # all_full = True
            # for line in lines:
            #     delivered = line.delivered_qty or 0.0
            #     full_qty = line.packing_qty or 0.0
            #
            #     if delivered <= 0:
            #         all_full = False
            #     if delivered < full_qty:
            #         all_full = False
            #     if delivered > 0:
            #         all_zero = False
            #
            # if all_zero:
            #     rec.delivery_state = 'draft'
            # elif all_full:
            #     rec.delivery_state = 'full'
            # else:
            #     rec.delivery_state = 'partial'
            rec.delivery_state = 'full' if rec.delivery_count > 0.0 else 'draft'

    # ---------------------------------------------------------
    # Actions: confirm / cancel / draft
    # ---------------------------------------------------------
    def action_confirm(self):
        for rec in self:
            if rec.state != 'draft':
                raise UserError(_('Only draft packing lists can be confirmed.'))
            if not rec.packing_lists_line_ids:
                raise UserError(_('Please add some items before confirming.'))
            # if any(not line.packing_qty for line in rec.packing_lists_line_ids):
            #     if rec.type == 'receipt':
            #         raise UserError(_('Please fill the packing qty before confirming.'))
            #     if rec.type == 'delivery':
            #         raise UserError(_('Please fill the shipping qty before confirming.'))
            rec.packing_lists_line_ids.filtered(lambda x: x.packing_qty > 0.0).check_lot()
            rec.write({'state': 'done'})
        return True

    def action_approve(self):
        for rec in self:
            rec.write({'state': 'done'})

    def action_cancel(self):
        for rec in self:
            if rec.state == 'done' and (rec.delivery_count != 0 or rec.picking_count != 0):
                raise UserError(_('Completed packing lists cannot be cancelled.'))
            rec.write({'state': 'cancel'})
        return True

    def action_draft(self):
        for rec in self:
            if rec.state != 'cancel' and (rec.delivery_count != 0 or rec.picking_count != 0):
                raise UserError(_('Only cancelled packing lists can be reset to draft.'))
            rec.write({'state': 'draft'})
        return True

    # ---------------------------------------------------------
    # Action to open wizard (kept for compatibility)
    # ---------------------------------------------------------
    # def action_generate_picking(self):
    #     return {
    #         'type': 'ir.actions.act_window',
    #         'name': _('Receipts/Deliveries'),
    #         'res_model': 'packing.lists',
    #         'view_mode': 'form',
    #         'res_id': self.id,
    #         'target': 'new',
    #         # view reference kept same (adjust your XML view id if different)
    #         'views': [(self.env.ref('stock_packing_lists.packing_lists_form_view_wizard').id, 'form')] if self.env.ref(
    #             'stock_packing_lists.packing_lists_form_view_wizard', raise_if_not_found=False) else None,
    #     }

    def action_view_picking(self):
        self.ensure_one()
        restricted_code = 'incoming' if self.type == 'receipt' else 'outgoing'
        return {
            "type": "ir.actions.act_window",
            "res_model": "stock.picking",
            "domain": [('packing_lists_id', '=', self.id)],
            "name": _("Pickings"),
            'view_mode': 'list,form',
            'context': {'restricted_picking_type_code': restricted_code},
        }

    def action_view_shipping_tempo(self):
        self.ensure_one()
        return {
            "type": "ir.actions.act_window",
            "res_model": "order.tempo",
            "domain": [('packing_list_id', '=', self.id)],
            "name": _("Pickings"),
            'view_mode': 'list,form',
        }

    @api.depends(
        'state',
        'type',
        'picking_ids.state',
        'picking_ids.picking_type_code',
        'remaining_document_ids.state',
        'packing_lists_line_ids.packing_qty',
        'packing_lists_line_ids.actual_done_qty',
        'packing_lists_line_ids.lot_line.quantity',
        'packing_lists_line_ids.lot_line.actual_done_qty',
    )
    def _compute_can_create_remaining_document(self):
        for packing_list in self:
            has_active_document = any(
                document.state != 'cancel'
                for document in packing_list.remaining_document_ids
            )
            packing_list.can_create_remaining_document = (
                    packing_list.state == 'done'
                    and packing_list._has_done_or_cancelled_picking()
                    and not has_active_document
                    and packing_list._has_remaining_done_qty()
            )

    def _has_done_or_cancelled_picking(self):
        self.ensure_one()
        picking_type_code = 'incoming' if self.type == 'receipt' else 'outgoing'
        return any(
            picking.state in ('done', 'cancel')
            and picking.picking_type_code == picking_type_code
            for picking in self.picking_ids
        )

    def _has_remaining_done_qty(self):
        self.ensure_one()
        for line in self.packing_lists_line_ids:
            if line.lot_line:
                if any(
                        float_compare(
                            lot_line.quantity,
                            lot_line.actual_done_qty,
                            precision_rounding=lot_line.uom_id.rounding,
                        ) > 0
                        for lot_line in line.lot_line
                ):
                    return True
            elif float_compare(
                    line.packing_qty,
                    line.actual_done_qty,
                    precision_rounding=line.uom_id.rounding,
            ) > 0:
                return True
        return False

    def action_create_remaining_document(self):
        self.ensure_one()
        if not self._has_done_or_cancelled_picking():
            raise UserError(_('Please validate or cancel the receipt or delivery first.'))
        if not self.can_create_remaining_document:
            raise UserError(_('There is no remaining quantity to create.'))

        line_commands = []
        for line in self.packing_lists_line_ids:
            lot_commands = []
            if line.lot_line:
                remaining_qty = 0.0
                for lot_line in line.lot_line:
                    lot_remaining_qty = lot_line.quantity - lot_line.actual_done_qty
                    if float_compare(
                            lot_remaining_qty,
                            0.0,
                            precision_rounding=lot_line.uom_id.rounding,
                    ) <= 0:
                        continue
                    lot_values = lot_line.copy_data({
                        'line_id': False,
                        'quantity': lot_remaining_qty,
                    })[0]
                    lot_commands.append(Command.create(lot_values))
                    remaining_qty += lot_remaining_qty
            else:
                remaining_qty = line.packing_qty - line.actual_done_qty

            if float_compare(
                    remaining_qty,
                    0.0,
                    precision_rounding=line.uom_id.rounding,
            ) <= 0:
                continue

            line_values = line.copy_data({
                'packing_lists_id': False,
                'packing_qty': remaining_qty,
                'original_uom': line.uom_id.id,
                'original_qty': remaining_qty,
                'lot_line': lot_commands,
            })[0]
            line_commands.append(Command.create(line_values))

        if not line_commands:
            raise UserError(_('There is no remaining quantity to create.'))

        defaults = self.default_get(['name', 'date', 'schedule_date'])
        new_document = self.copy({
            **defaults,
            'state': 'draft',
            'source_remaining_id': self.id,
            'packing_lists_line_ids': line_commands,
            'to_skip_remaining_balance': True,
        })
        action_name = _('Packing List') if self.type == 'receipt' else _('Shipping Note')
        return {
            'type': 'ir.actions.act_window',
            'name': action_name,
            'res_model': 'packing.lists',
            'res_id': new_document.id,
            'view_mode': 'form',
            'target': 'current',
        }

    def create_order_tempo(self, picking):
        """Create corresponding order.tempo record from this packing list"""
        self.ensure_one()
        order_tempo_vals = {
            'packing_list_id': self.id,
            'type': self.type,
            'partner_id': self.partner_id.id,
            'address': self.partner_id.contact_address_complete or self.partner_id.street,
            'date': self.date,
            'warehouse_id': self.warehouse_id.id,
            'sale_order_id': self.sale_order_id.id if self.type == 'delivery' else False,
            'purchase_order_id': self.purchase_order_id.id if self.type == 'receipt' else False,
            'picking_id': picking.id,
            'car_no': self.car_no,
        }

        # Create the Order Tempo record
        order_tempo = self.env['order.tempo'].create(order_tempo_vals)

        # Add lines to Order Tempo from packing list lines
        tempo_lines = []
        for line in self.packing_lists_line_ids:
            if line.generate_qty > 0:
                tempo_lines.append((0, 0, {
                    'product_id': line.product_id.id if line.product_id else False,
                    'description': line.product_description or (
                        line.product_id.display_name if line.product_id else '/'),
                    'product_uom': line.uom_id.id if line.uom_id else False,
                    'quantity': line.generate_qty,
                }))
        order_tempo.line_ids = tempo_lines

        return order_tempo

    def _check_delivery_stock_availability(self, location_src):
        StockQuant = self.env['stock.quant']

        for line in self.packing_lists_line_ids.filtered(lambda l: l.packing_qty > 0):
            if not line.product_id:
                continue

            # Convert packing qty to inventory UoM
            required_qty = line.uom_id._compute_quantity(
                line.packing_qty,
                line.product_id.uom_id,
                rounding_method='HALF-UP'
            )

            # If product is lot-tracked → check specific lot(s)
            if line.product_id.tracking == 'lot':
                if not line.lot_line:
                    raise ValidationError(
                        _('Product %s requires a lot, but none is defined.')
                        % line.product_id.display_name
                    )

                # Check each lot line individually
                for lot_line in line.lot_line:
                    if not lot_line.quant_id:
                        raise ValidationError(
                            _('No stock quant found for lot line in product %s')
                            % line.product_id.display_name
                        )

                    # Convert lot line quantity to inventory UoM
                    lot_required_qty = line.uom_id._compute_quantity(
                        lot_line.quantity,
                        line.product_id.uom_id,
                        rounding_method='HALF-UP'
                    )

                    if lot_line.quant_id.available_quantity < lot_required_qty:
                        raise UserError(_(
                            'Not enough stock for product:\n'
                            '• Product: %(product)s\n'
                            '• Lot: %(lot)s\n'
                            '• Required: %(req).4f %(uom)s\n'
                            '• Available: %(avail).4f %(uom)s\n'
                            '• Location: %(loc)s'
                        ) % {
                                            'product': line.product_id.display_name,
                                            'lot': lot_line.quant_id.lot_id.name,
                                            'req': lot_required_qty,
                                            'avail': lot_line.quant_id.available_quantity,
                                            'uom': (line.product_id.uom_id).name,
                                            'loc': self.env['stock.location'].browse(location_src).display_name,
                                        })
            else:
                # For non-lot tracked products, check overall availability
                domain = [
                    ('product_id', '=', line.product_id.id),
                    ('location_id', '=', location_src),
                ]
                quants = StockQuant.search(domain)
                available_qty = sum(quants.mapped('available_quantity'))

                if available_qty < required_qty:
                    raise UserError(_(
                        'Not enough stock for product:\n'
                        '• Product: %(product)s\n'
                        '• Required: %(req).4f %(uom)s\n'
                        '• Available: %(avail).4f %(uom)s\n'
                        '• Location: %(loc)s'
                    ) % {
                                        'product': line.product_id.display_name,
                                        'req': required_qty,
                                        'avail': available_qty,
                                        'uom': (line.product_id.uom_id).name,
                                        'loc': self.env['stock.location'].browse(location_src).display_name,
                                    })

    def _sync_lot_measure_values_to_move_lines(self, picking):
        for line in self.packing_lists_line_ids:
            for lot_line in line.lot_line:
                lot_name = lot_line.quant_id.lot_id.name or lot_line.lot
                move_lines = picking.move_line_ids.filtered(
                    lambda ml: ml.move_id.packing_lists_line_id == line
                               and lot_name
                               and (ml.lot_id.name or ml.lot_name) == lot_name
                )
                move_lines.write({
                    'total_meter': lot_line.total_meter,
                    'meter_pr_mt': lot_line.meter_pr_mt,
                    'total_ft': lot_line.total_ft,
                    'ft_per_mt': lot_line.ft_per_mt,
                })

    def _has_quality_control_points(self, picking_type):
        self.ensure_one()
        if not picking_type or picking_type.code != 'incoming':
            return False
        product_ids = self.packing_lists_line_ids.filtered(
            lambda line: line.packing_qty > 0 and line.product_id
        ).mapped('product_id')
        if not product_ids:
            return False
        quality_point_domain = self.env['quality.point']._get_domain(
            product_ids,
            picking_type
        )
        return bool(self.env['quality.point'].sudo().search_count(quality_point_domain))

    # ---------------------------------------------------------
    # Generate picking (create stock.picking + moves) for both types
    # ---------------------------------------------------------
    def action_generate_confirm(self):
        self.ensure_one()
        if self.state != 'done':
            raise UserError(_('Only done packing lists can generate receipts or deliveries.'))

        if not self.packing_lists_line_ids.filtered(lambda l: l.packing_qty > 0):
            raise UserError(_('No Qty to generate.'))

        if not self.warehouse_id:
            raise ValidationError(_('Not Found Warehouse.'))

        restricted_code = 'incoming' if self.type == 'receipt' else 'outgoing'

        # Choose picking type & locations according to type
        if self.type == 'receipt':
            picking_type = self.picking_type_id or self.warehouse_id.in_type_id
            if not picking_type:
                raise ValidationError(_('No incoming picking type defined for this warehouse.'))
            location_src = picking_type.default_location_src_id and picking_type.default_location_src_id.id or False
            location_dest = self.location_dest_id and self.location_dest_id.id or (
                    self.warehouse_id.lot_stock_id and self.warehouse_id.lot_stock_id.id)
        else:  # delivery
            picking_type = self.picking_type_id or self.warehouse_id.out_type_id
            if not picking_type:
                raise ValidationError(_('No outgoing picking type defined for this warehouse.'))
            location_src = self.location_id and self.location_id.id or (
                    self.warehouse_id.lot_stock_id and self.warehouse_id.lot_stock_id.id)
            # For delivery, destination is partner's customer location (or picking type default dest)
            location_dest = self.location_dest_id and self.location_dest_id.id or (
                    picking_type.default_location_dest_id and picking_type.default_location_dest_id.id)

        if not location_src:
            raise ValidationError(_('Not Defined Source Location.'))
        if not location_dest:
            raise ValidationError(_('Not Defined Destination Location.'))
        if self.type == 'delivery':
            self._check_delivery_stock_availability(location_src)

        # Build origin string
        origin = self.name
        if self.type == 'receipt' and self.purchase_order_id:
            origin = f"{self.name} , {self.purchase_order_id.name}"
        elif self.type == 'delivery' and self.sale_order_id:
            origin = f"{self.name} , {self.sale_order_id.name}"

        picking_vals = {
            'name': '/',
            'partner_id': self.partner_id.id or False,
            'picking_type_id': picking_type.id,
            'location_id': location_src,
            'location_dest_id': location_dest,
            'scheduled_date': self.schedule_date,
            'origin': origin,
            'packing_lists_id': self.id,
            'company_id': self.company_id.id,
            'res_branch_id': self.res_branch_id.id,
            'order_confirm_date': self.confirmed_date,

            # Define Term & Condition
            'loading_at': self.loading_at,
            'unloading_at': self.unloading_at,
            'delivery_date': self.delivery_date,
            'tc_info': self.tc_info,
            'other_service': self.other_service,
            'contact_info': self.contact_info,
            'truck_info': self.truck_info,
            'delivery_address': self.delivery_address,
            'order_type_id': self.order_type_id,
            'note_html_to_text': self.note,
            'need_quality_check': self._has_quality_control_points(picking_type),
        }
        if self.type == 'receipt' and self.purchase_order_id:
            picking_vals['purchase_id'] = self.purchase_order_id.id
            picking_vals['purchase_sequence_type_id'] = self.purchase_sequence_type_id.id
            picking_vals['vendor_address'] = self.vendor_address
            picking_vals['order_type'] = self.order_type
            picking_vals['order_type_id'] = self.order_type_id.id
            picking_vals['request_type'] = self.request_type
        if self.type == 'delivery' and self.sale_order_id:
            picking_vals['sale_id'] = self.sale_order_id.id
            picking_vals['car_no'] = self.car_no
            picking_vals['stock_reserve_ids'] = self.stock_reserve_ids.ids
            picking_vals['order_type_id'] = self.order_type_id.id
            picking_vals['note_html_to_text'] = self.note
            picking_vals['team_id'] = self.team_id.id
            picking_vals['sales_types_id'] = self.sales_types_id.id
            picking_vals['industry_ids'] = self.industry_ids.ids

        picking = self.env['stock.picking'].create(picking_vals)
        self.create_order_tempo(picking)
        moves = []
        for line in self.packing_lists_line_ids.filtered(lambda l: l.packing_qty > 0):
            # Determine line-specific source/dest (fall back to picking vals)
            move_src = location_src
            move_dest = location_dest
            convert_qty = line.uom_id._compute_quantity(line.packing_qty,
                                                        line.product_id.inventory_uom_id,
                                                        rounding_method='HALF-UP') if line.product_id.inventory_uom_id else line.packing_qty
            convert_uom_id = line.product_id.inventory_uom_id if line.product_id.inventory_uom_id else line.uom_id
            move_vals = {
                'picking_id': picking.id,
                'name': line.product_id and line.product_id.display_name or line.product_description or '/',
                'location_id': move_src,
                'location_dest_id': move_dest,
                'product_id': line.product_id and line.product_id.id or False,
                # 'product_uom': line.uom_id and line.uom_id.id or False,
                # 'product_uom_qty': line.packing_qty,
                'product_uom': convert_uom_id and convert_uom_id.id or False,
                'product_uom_qty': convert_qty,
                'tc_qty': convert_qty,
                'description_picking': line.remark,
                'coil_no': line.coil_no,
                'color': line.color,
                'size': line.size,
                'net_weight': line.net_weight,
                'gross_weight': line.gross_weight,
                'length': line.length,
                'm_ton': line.m_ton,
                'kgs_m': line.kgs_m,
                'coil': line.coil,
                'purchase_line_id': line.purchase_line_id.id if self.type == 'receipt' and line.purchase_line_id else False,
                'price_unit': line.price_unit if self.type == 'receipt' and line.price_unit else False,
                'sale_line_id': line.sale_line_id.id if self.type == 'delivery' and line.sale_line_id else False,
                'car_no': line.car_no,
                'sale_uom_id': line.sale_uom_id.id,
                'sale_qty': line.sale_qty,
                'packing_lists_line_id': line.id,
                'remark' : line.remark,

            }
            if line.product_id.tracking == 'lot':
                if self.type == 'receipt':
                    if not line.lot_line:
                        raise ValidationError(_('No lot available for receipt.'))
                    # move_vals.update({
                    #     'move_line_ids': [(0, 0, {
                    #         'product_id': line.product_id and line.product_id.id or False,
                    #         'quantity': line.generate_qty,
                    #         # 'quantity_product_uom': line.generate_qty,
                    #         'product_uom_id': line.uom_id and line.uom_id.id or False,
                    #         'lot_name': line.lot,
                    #     }), ]
                    # })
                    # self.env['stock.lot'].create({
                    #     'product_id': line.product_id.id,
                    #     'product_qty': line.
                    # })
                    # move_vals.update({'pack_lot_name': line.lot})
                elif self.type == 'delivery':
                    if not line.lot_line:
                        raise ValidationError(_('No lot available for Delivery.'))
                    # move_vals.update({
                    #     'move_line_ids': [(0, 0, {
                    #         # 'product_id': line.product_id.id if line.product_id else False,
                    #         'quantity': line.generate_qty,
                    #         # 'product_uom_id': line.uom_id.id if line.uom_id else False,
                    #         'quant_id': self.env['stock.quant'].search([('lot_id', '=', i.id), ('available_quantity', '>', 0)], limit=1).id,
                    #         'lot_id': i.id,
                    #     }) for i in line.lot_ids]
                    #
                    # })
                    # move_vals.update({'lot_ids': [(6, 0, line.lot_ids.ids)]})
                    # move_vals.update({'pack_lot_ids': [(6, 0, line.lot_ids.ids)]})
            # else:
            #     move_vals.update({'quantity': convert_qty})
            moves.append((0, 0, move_vals))

            # update line counters depending on type
            if self.type == 'receipt':
                line.receipted_qty = (line.receipted_qty or 0.0) + line.packing_qty
            else:
                line.delivered_qty = (line.delivered_qty or 0.0) + line.packing_qty

            # after generating, zero out generate_qty
            # line.generate_qty = 0.0
        if moves:
            picking.write({'move_ids_without_package': moves})
            for i in picking.move_ids_without_package:
                if i.product_id.tracking != 'lot':
                    i.quantity = i.product_uom_qty
            picking.action_confirm()
            for i in picking.move_ids_without_package:
                if i.product_id.tracking == 'lot':
                    i.quantity = i.product_uom_qty
            self._sync_lot_measure_values_to_move_lines(picking)

            # picking.move_ids_without_package({
            #     'move_line_ids': [(0, 0, {
            #         'product_id': line.product_id and line.product_id.id or False,
            #         'quantity': line.generate_qty,
            #         'product_uom_id': line.uom_id and line.uom_id.id or False,
            #         'lot_name': line.lot,
            #     }), ]
            # })
        if self.type == 'receipt':
            wizard = self.env['packing.list.backorder.confirmation'].create({
                'packing_list_id': self.id,
                'picking_id': picking.id,
            })
            if self.skip_backorder:
                wizard.action_cancel_backorder()
            else:
                wizard.action_create_backorder()

        else:
            if (
                    not self.env.context.get('skip_packing_list_backorder_wizard')
                    and self._has_backorder_qty()
            ):
                wizard = self.env['packing.list.backorder.confirmation'].create({
                    'packing_list_id': self.id,
                    'picking_id': picking.id,
                })
                return {
                    'name': _('Create Backorder?'),
                    'type': 'ir.actions.act_window',
                    'res_model': 'packing.list.backorder.confirmation',
                    'view_mode': 'form',
                    'views': [(False, 'form')],
                    'res_id': wizard.id,
                    'target': 'new',
                }

        return {
            'type': 'ir.actions.act_window',
            'name': _('Picking'),
            'res_model': 'stock.picking',
            'res_id': picking.id,
            'view_mode': 'form',
            'target': 'current',
            'context': {'restricted_picking_type_code': restricted_code},
        }

    def _has_backorder_qty(self):
        for line in self.packing_lists_line_ids:
            uom_id = line.save_uom_id
            if not uom_id or not line.original_uom:
                continue
            if uom_id != line.original_uom:
                original_qty = line.original_uom._compute_quantity(
                    line.original_qty,
                    uom_id,
                    rounding_method='HALF-UP',
                )
            else:
                original_qty = line.original_qty
            if float_compare(
                    line.save_qty,
                    original_qty,
                    precision_rounding=uom_id.rounding,
            ) < 0:
                return True
        return False

    def _apply_no_backorder_quantities(self):
        """Keep only the generated quantity on this document.

        When the user decides not to create a backorder, the remaining quantity
        must stay available on the source PO/SO. The source document computes
        its remaining quantity from packing list line original quantities, so
        this method trims the current lines to the actually generated quantity.
        """
        for line in self.packing_lists_line_ids:
            if not line.save_uom_id or not line.original_uom:
                continue

            original_qty = line.original_qty
            if line.original_uom != line.save_uom_id:
                original_qty = line.original_uom._compute_quantity(
                    line.original_qty,
                    line.save_uom_id,
                    rounding_method='HALF-UP',
                )

            if float_compare(
                    line.save_qty,
                    original_qty,
                    precision_rounding=line.save_uom_id.rounding,
            ) >= 0:
                continue

            line.write({
                'original_uom': line.save_uom_id.id,
                'original_qty': line.save_qty,
                'org_lot_ids': line.reserve_lot_ids,
            })

    def _generate_backorder(self):
        """
        check remaining qty from packing list lines and create backorder for them
        :return: new backorder packing list record (recordset) or False if no backorder is needed
        :rtype: recordset | False
        """
        back_order_lines = []
        for line in self.packing_lists_line_ids:
            remaining_qty = 0
            uom_id = line.save_uom_id
            if not uom_id == line.original_uom:
                converted_origin_qty = line.original_uom._compute_quantity(line.original_qty, uom_id,
                                                                           rounding_method='HALF-UP')
                remaining_qty += converted_origin_qty - line.save_qty if line.save_qty < converted_origin_qty else remaining_qty
                line.original_qty = converted_origin_qty
            else:
                remaining_qty += line.original_qty - line.save_qty if line.save_qty < line.original_qty else remaining_qty
                line.original_qty = line.original_qty - remaining_qty
            if not remaining_qty > 0:
                continue
            # new_original_qty = uom_id._compute_quantity(remaining_qty, line.original_uom,
            #                                                  rounding_method='HALF-UP') \
            #     if line.original_uom != uom_id else remaining_qty
            back_order_line = line.copy()
            # remaining_qty = uom_id._compute_quantity(remaining_qty,
            #                                               line.product_id.sale_uom_id,
            #                                               rounding_method='HALF-UP') if self.type == 'delivery' and line.product_id.sale_uom_id else remaining_qty
            back_lots = line.org_lot_ids - line.reserve_lot_ids
            back_order_line.write({
                'uom_id': line.save_uom_id.id,
                'packing_qty': remaining_qty,
                'original_qty': remaining_qty,
                'original_uom': line.save_uom_id.id,
                'reserve_lot_ids': [(6, 0, back_lots.ids)],
                'available_lot_ids': [(6, 0, back_lots.ids)],
                'org_lot_ids': [(6, 0, back_lots.ids)],
                'lot_line': self.get_lot_lines(line, line.packing_lists_id.warehouse_id, back_lots),
            })
            back_order_lines.append(back_order_line)
            line.org_lot_ids = [(6, 0, line.reserve_lot_ids.ids)]
        if not back_order_lines:
            return False
        defaults = self.default_get(['name', 'date', 'schedule_date'])
        new_packing_list = self.copy({
            **defaults,
            'packing_lists_line_ids': [Command.link(line.id) for line in back_order_lines],
        })
        return new_packing_list

    def get_lot_lines(self, line, wh_id, lots):
        if not lots:
            return []

        vals = []

        for lot in lots:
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
                    'quantity': line.product_id.uom_id._compute_quantity(quant.available_quantity, uom_id,
                                                                         rounding_method='HALF-UP'),
                }))

        return vals

    # def _generate_backorder(self):
    #     """
    #     check remaining qty from packing list lines and create backorder for them
    #     :return: new backorder packing list record (recordset) or False if no backorder is needed
    #     :rtype: recordset | False
    #     """
    #     back_order_lines = []
    #     for line in self.packing_lists_line_ids:
    #         remaining_qty = 0
    #         if not line.uom_id == line.original_uom:
    #             converted_origin_qty = line.original_uom._compute_quantity(line.original_qty, line.uom_id,
    #                                                                        rounding_method='HALF-UP')
    #             remaining_qty += converted_origin_qty - line.packing_qty if line.packing_qty < converted_origin_qty else remaining_qty
    #             line.original_qty = line.uom_id._compute_quantity(converted_origin_qty - remaining_qty,
    #                                                               line.original_uom, rounding_method='HALF-UP')
    #         else:
    #             remaining_qty += line.original_qty - line.packing_qty if line.packing_qty < line.original_qty else remaining_qty
    #             line.original_qty = line.original_qty - remaining_qty
    #         if not remaining_qty > 0:
    #             continue
    #         new_original_qty = line.uom_id._compute_quantity(remaining_qty, line.original_uom,
    #                                                          rounding_method='HALF-UP') \
    #             if line.original_uom != line.uom_id else remaining_qty
    #         back_order_line = line.copy()
    #         remaining_qty = line.uom_id._compute_quantity(remaining_qty,
    #                                                       line.product_id.sale_uom_id,
    #                                                       rounding_method='HALF-UP') if self.type == 'delivery' and line.product_id.sale_uom_id else remaining_qty
    #         back_order_line.write({
    #             'uom_id': line.product_id.sale_uom_id.id if self.type == 'delivery' and line.product_id.sale_uom_id else line.uom_id.id,
    #             'packing_qty': remaining_qty,
    #             'original_qty': new_original_qty,
    #         })
    #         back_order_lines.append(back_order_line)
    #     if not back_order_lines:
    #         return False
    #     defaults = self.default_get(['name', 'date', 'schedule_date'])
    #     new_packing_list = self.copy({
    #         **defaults,
    #         'packing_lists_line_ids': [Command.link(line.id) for line in back_order_lines],
    #     })
    #     return new_packing_list

    # for report_py3o
    def get_print_time(self):
        utc_now = datetime.utcnow()
        real_time = utc_now + timedelta(hours=6, minutes=30)
        return real_time.strftime("%H:%M:%S")

    def get_reserves(self):
        reserve_list = self.stock_reserve_ids.mapped('name')
        return ", ".join(reserve_list) if reserve_list else ""


class PackingListsLine(models.Model):
    _name = 'packing.lists.line'
    _description = 'Packing Lists Line'
    _rec_name = 'product_id'

    name = fields.Text(string="Description")
    packing_lists_id = fields.Many2one('packing.lists', string='Packing List', ondelete='cascade', required=True)
    packing_list_state = fields.Selection(related='packing_lists_id.state', string='Packing List State')
    product_id = fields.Many2one('product.product', string='Product', required=True)
    product_code = fields.Char(
        related='product_id.default_code',
        string='Product Code',
        store=True,
        readonly=True
    )
    allow_uom_ids = fields.Many2many('uom.uom', related='product_id.allow_uom_ids')
    uom_id = fields.Many2one('uom.uom', string='UOM', required=True,
                             domain="[('category_id', '=', product_uom_category_id), ('id', 'in', allow_uom_ids)]")
    product_uom_category_id = fields.Many2one(related='product_id.uom_id.category_id', readonly=True)

    # Quantities for purchase / sale flows (only one will be used depending on packing.list.type)
    purchase_order_qty = fields.Float(string='Purchase Order Qty', digits='Product Unit of Measure', default=0.0,
                                      compute='_compute_so_po_balance')
    sale_order_qty = fields.Float(string='Sale Order Qty', digits='Product Unit of Measure', default=0.0,
                                  compute='_compute_so_po_balance')

    packing_qty = fields.Float(string='Packed Qty', digits='Product Unit of Measure', default=0.0)
    generate_qty = fields.Float(string='Generate Qty', store=True, default=0.0, digits='Product Unit of Measure')
    receipted_qty = fields.Float(string='Receipted Qty', store=True, default=0.0, digits='Product Unit of Measure')
    delivered_qty = fields.Float(string='Delivered Qty', store=True, default=0.0, digits='Product Unit of Measure')
    po_balance = fields.Float(string='PO Balance', compute='_compute_so_po_balance', store=True,
                              digits='Product Unit of Measure')
    so_balance = fields.Float(string='SO Balance', compute='_compute_so_po_balance', store=True,
                              digits='Product Unit of Measure')
    price_unit = fields.Float(string='Price Unit')
    picking_state = fields.Selection([
        ('draft', 'Draft'),
        ('partial', 'Partial'),
        ('full', 'Fully')],
        string='Picking Status', compute='_compute_picking_state', store=True)

    purchase_line_id = fields.Many2one('purchase.order.line', string='Purchase Line')
    sale_line_id = fields.Many2one('sale.order.line', string='Sale Line')
    remark = fields.Char(string='Remark')
    generated_qty = fields.Float(string='Generated Qty', compute='_compute_generated_qty',
                                 digits='Product Unit of Measure')
    actual_done_qty = fields.Float(
        string='Actual Done Qty',
        compute='_compute_actual_done_qty',
        digits='Product Unit of Measure',
    )
    stock_move_ids = fields.One2many(
        'stock.move',
        'packing_lists_line_id',
        string='Stock Moves',
        readonly=True,
    )

    # Product details
    coil_no = fields.Char(string="Coil No")
    product_description = fields.Char(string="Product Description")
    color = fields.Char(string="Color")
    size = fields.Char(string="Size")
    net_weight = fields.Float(string="Net Weight", digits='Stock Weight')
    gross_weight = fields.Float(string="Gross Weight", digits='Stock Weight')
    length = fields.Float(string="Length", digits='Product Unit of Measure')
    m_ton = fields.Float(string="M/TON")
    kgs_m = fields.Float(string="KGS/M")
    coil = fields.Float(string="COIL")
    location_id = fields.Many2one('stock.location', string="Source Location", related='packing_lists_id.location_id',
                                  store=True)
    lot = fields.Char(string="Lot")
    lot_ids = fields.Many2many('stock.lot', string='Lots',
                               domain="[('product_id', '=', product_id), ('location_id', '=', location_id)]")
    show_lot = fields.Boolean(string="Show Lot", compute='_compute_show_lot')
    sec_uom = fields.Float(string='Secondary UOM')
    original_uom = fields.Many2one('uom.uom', 'Original UOM', store=True)
    original_qty = fields.Float('Original Qty', store=True, digits='Product Unit of Measure')
    is_inventory_uom = fields.Boolean('Is Inventory Uom', compute='_compute_is_inventory_uom')
    car_no = fields.Char('Car No.')
    ori_base_qty = fields.Float('Base ORI Qty', compute='_compute_ori_base_qty', digits='Product Unit of Measure',
                                default=1,
                                store=True)
    lot_line = fields.One2many('packing.lists.lot', 'line_id', string="LOT Line")
    state = fields.Selection([
        ('draft', 'Draft'),
        ('confirm', 'Confirm'),
        ('done', 'Done'),
        ('cancel', 'Cancelled')],
        string='Status', related='packing_lists_id.state')
    reserve_lot_ids = fields.Many2many('stock.lot', 'reserve_lot_rel', 'reserve_id', 'lot_id', string="Lot Serial")
    available_lot_ids = fields.Many2many('stock.lot', 'available_lot_rel', 'available_id', 'lot_id', string="Available Lot Serial")
    save_qty = fields.Float(string='Save Qty', digits='Product Unit of Measure', compute='set_save_uom_qty', store=True)
    save_uom_id = fields.Many2one('uom.uom', string="Save Uom", compute='set_save_uom_qty', store=True)
    # onhand_qty_by_lot = fields.Float(string='On hand by Lot',digits='Product Unit of Measure', compute='_compute_onhand_qty_by_lot', store=True)
    #
    # @api.depends('reserve_lot_ids', 'reserve_lot_ids.product_id')
    # def _compute_onhand_qty_by_lot(self):
    #     for line in self:
    #         line.onhand_qty_by_lot = sum(
    #             line.reserve_lot_ids.mapped('product_qty')
    #         )
    not_allow_packing_qty = fields.Boolean('Allow Packing Qty', compute='set_not_allow_packing_qty', store=True)
    hide_sale_qty_uom = fields.Boolean(
        compute='_compute_hide_sale_qty_uom'
    )

    @api.depends(
        'product_id.product_tmpl_id',
        'product_id.product_tmpl_id.inventory_uom_id',
        'product_id.product_tmpl_id.inventory_uom_id.is_ton_only'
    )
    def _compute_hide_sale_qty_uom(self):
        for line in self:
            line.hide_sale_qty_uom = bool(
                line.product_id.product_tmpl_id
                and line.product_id.product_tmpl_id.inventory_uom_id
                and line.product_id.product_tmpl_id.inventory_uom_id.is_ton_only
            )

    def get_not_allow_packing_qty(self):
        return False

    @api.depends('product_id')
    def set_not_allow_packing_qty(self):
        for rec in self:
            rec.not_allow_packing_qty = rec.get_not_allow_packing_qty()

    @api.depends('product_id', 'packing_qty', 'uom_id')
    def set_save_uom_qty(self):
        for rec in self:
            uom_id = None
            qty = 0.0
            # and rec.packing_qty > 0
            if rec.product_id and rec.uom_id:
                if rec.purchase_line_id:
                    uom_id = rec.purchase_line_id.product_uom.id
                    qty = rec.uom_id._compute_quantity(rec.packing_qty, rec.purchase_line_id.product_uom,
                                                       rounding_method='HALF-UP')
                elif rec.sale_line_id:
                    uom_id = rec.sale_line_id.sale_uom_id.id
                    qty = rec.uom_id._compute_quantity(rec.packing_qty, rec.sale_line_id.sale_uom_id,
                                                       rounding_method='HALF-UP')
                else:
                    uom_id = rec.product_id.uom_id.id
                    qty = rec.uom_id._compute_quantity(rec.packing_qty, rec.product_id.uom_id,
                                                       rounding_method='HALF-UP')
            rec.save_uom_id = uom_id
            rec.save_qty = qty

    # @api.constrains('packing_qty')
    # def _check_packing_qty_vs_lot_qty(self):
    #     for rec in self:
    #         if rec.lot_line:
    #             total_qty = sum(rec.lot_line.mapped('quantity'))
    #             # if rec.packing_qty != total_qty:
    #             if float_compare(rec.packing_qty,total_qty,precision_rounding=rec.uom_id.rounding) != 0:
    #                 raise ValidationError(
    #                     _('Packing Qty (%s) must match total Lot Qty (%s).')
    #                     % (rec.packing_qty, total_qty)
    #                 )

    def check_lot(self):
        for rec in self:
            if rec.show_lot and not rec.lot_line and rec.packing_qty > 0.0:
                raise ValidationError(
                    _('Need Lot / Serial No for %s') % rec.product_id.name
                )

    def check_duplicate_lot(self):
        for rec in self:
            lot_names = rec.lot_line.filtered(lambda l: l.lot).mapped('lot')
            if len(lot_names) != len(set(lot_names)):
                raise ValidationError(
                    _('Duplicate Lot / Serial No. is not allowed!')
                )

    def action_set_lot(self):
        self.check_duplicate_lot()
        for rec in self:
            rec.lot_line.check_quantity()
            rec.reserve_lot_ids = [(6, 0, rec.lot_line.mapped('quant_id.lot_id').ids)]
            rec.packing_qty = sum(rec.lot_line.mapped('quantity'))
            rec._onchange_packing_qty()

    @api.depends('packing_qty', 'uom_id', 'original_qty', 'original_uom')
    def _compute_ori_base_qty(self):
        for rec in self:
            rec.ori_base_qty = rec.original_uom._compute_quantity(rec.original_qty, rec.product_id.uom_id,
                                                                  rounding_method='HALF-UP')

    def _compute_is_inventory_uom(self):
        for rec in self:
            rec.is_inventory_uom = True if rec.product_id.inventory_uom_id else False

    @api.onchange('packing_qty', 'uom_id')
    def _onchange_packing_qty(self):
        """
        checking whether changed uom generated qty is greater than original uom generated qty
        """
        for rec in self:
            # base_qty = rec.uom_id._compute_quantity(rec.packing_qty, rec.original_uom)
            # if base_qty > rec.original_qty:
            #     raise UserError('Quantity Exceeded Original Generated Quantity')
            over_tolerance = False
            if rec.purchase_line_id:
                tolerance_available_amt = rec.purchase_line_id.product_uom._compute_quantity(
                    rec.purchase_line_id.tolerance_available_amt, rec.product_id.uom_id, rounding_method='HALF-UP')
                over_tolerance = True if (tolerance_available_amt - (rec.base_qty - rec.ori_base_qty)) < 0.0 else False

            if rec.base_qty > rec.ori_base_qty and rec.sale_line_id:
                raise UserError('Quantity Exceeded Original Generated Quantity')

            if rec.base_qty > rec.ori_base_qty and rec.purchase_line_id and over_tolerance:
                raise UserError('Quantity Exceeded Original Generated Quantity')

    @api.depends(
        'uom_id',
        'packing_lists_id.type',
        'stock_move_ids.state',
        'stock_move_ids.picking_id.state',
        'stock_move_ids.picking_id.picking_type_code',
        'stock_move_ids.product_uom_qty',
        'stock_move_ids.product_uom',
    )
    def _compute_generated_qty(self):
        for line in self:
            quantity = 0.0
            picking_type_code = (
                'incoming' if line.packing_lists_id.type == 'receipt' else 'outgoing'
            )
            stock_moves = line.stock_move_ids.filtered(
                lambda move: move.state != 'cancel'
                             and move.picking_id.state != 'cancel'
                             and move.picking_id.picking_type_code == picking_type_code
            )
            for move in stock_moves:
                if move.product_uom and line.uom_id:
                    quantity += move.product_uom._compute_quantity(
                        move.product_uom_qty,
                        line.uom_id,
                        rounding_method='HALF-UP',
                    )
            line.generated_qty = quantity

    @api.depends(
        'uom_id',
        'packing_lists_id.type',
        'stock_move_ids.state',
        'stock_move_ids.picking_id.state',
        'stock_move_ids.location_id.usage',
        'stock_move_ids.location_dest_id.usage',
        'stock_move_ids.move_line_ids.quantity',
        'stock_move_ids.move_line_ids.product_uom_id',
        'stock_move_ids.returned_move_ids.state',
        'stock_move_ids.returned_move_ids.picking_id.state',
        'stock_move_ids.returned_move_ids.location_id.usage',
        'stock_move_ids.returned_move_ids.location_dest_id.usage',
        'stock_move_ids.returned_move_ids.move_line_ids.quantity',
        'stock_move_ids.returned_move_ids.move_line_ids.product_uom_id',
    )
    def _compute_actual_done_qty(self):
        for line in self:
            quantity = 0.0
            stock_moves = line._get_actual_done_stock_moves()
            for move_line in stock_moves.move_line_ids:
                sign = line._get_actual_done_move_sign(move_line.move_id)
                if sign and move_line.product_uom_id and line.uom_id:
                    quantity += sign * move_line.product_uom_id._compute_quantity(
                        move_line.quantity,
                        line.uom_id,
                        rounding_method='HALF-UP',
                    )
            line.actual_done_qty = quantity

    def _get_actual_done_stock_moves(self):
        self.ensure_one()
        moves = self.stock_move_ids
        moves_to_process = moves
        while moves_to_process:
            returned_moves = moves_to_process.mapped('returned_move_ids') - moves
            if not returned_moves:
                break
            moves |= returned_moves
            moves_to_process = returned_moves
        return moves.filtered(
            lambda move: move.state == 'done' and move.picking_id.state == 'done'
        )

    def _get_actual_done_move_sign(self, move):
        self.ensure_one()
        location_usage = move.location_id.usage
        location_dest_usage = move.location_dest_id.usage
        if self.packing_lists_id.type == 'receipt':
            if location_usage == 'supplier' and location_dest_usage == 'internal':
                return 1
            if location_usage == 'internal' and location_dest_usage == 'supplier':
                return -1
        elif self.packing_lists_id.type == 'delivery':
            if location_usage == 'internal' and location_dest_usage == 'customer':
                return 1
            if location_usage == 'customer' and location_dest_usage == 'internal':
                return -1
        return 0

    def qty_unit_convertor(self, field):
        if self.product_id and self.uom_id and self.product_id.allow_uom_ids and len(
                self.product_id.allow_uom_ids) == 2:
            if self.uom_id:
                sec_uom_uom_id = self.product_id.allow_uom_ids - self.uom_id
                if sec_uom_uom_id and len(sec_uom_uom_id) == 1:
                    # if field == 'sec_uom':
                    #     self.packing_qty = sec_uom_uom_id._compute_quantity(self.sec_uom, self.uom_id,
                    #                                                         rounding_method='HALF-UP')
                    if field == 'packing_qty':
                        self.sec_uom = self.uom_id._compute_quantity(self.packing_qty, sec_uom_uom_id,
                                                                     rounding_method='HALF-UP')

    @api.onchange('packing_qty')
    def qty_unit_convertor_packing_qty(self):
        for rec in self:
            rec.qty_unit_convertor('packing_qty')

    # @api.onchange('sec_uom')
    # def qty_unit_convertor_sec_uom(self):
    #     for rec in self:
    #         rec.qty_unit_convertor('sec_uom')

    @api.depends('product_id')
    def _compute_show_lot(self):
        for rec in self:
            rec.show_lot = rec.product_id.tracking == 'lot'

    @api.depends('purchase_order_qty', 'sale_order_qty', 'packing_qty', 'packing_lists_id',
                 'sale_line_id.packing_lists_line_ids', 'purchase_line_id.packing_lists_line_ids',
                 'sale_line_id.packing_lists_line_ids.packing_qty',
                 'purchase_line_id.packing_lists_line_ids.packing_qty')
    def _compute_so_po_balance(self):
        for rec in self:
            sale_order_qty = 0.0
            purchase_order_qty = 0.0
            if rec.id:
                pack_qty = rec.get_pack_qty() + rec.base_qty
                if rec.packing_lists_id and rec.packing_lists_id.type == 'delivery':
                    rec.so_balance = (rec.sale_line_id.base_qty or 0.0) - (pack_qty or 0.0)
                    sale_order_qty = rec.sale_line_id.sale_qty - rec.sale_line_id.done_packing_qty
                else:
                    # rec.po_balance = ((rec.purchase_line_id.base_qty or 0.0) - (rec.packing_qty or 0.0))
                    rec.po_balance = ((rec.purchase_line_id.base_qty or 0.0) - (pack_qty or 0.0))
                    purchase_order_qty = rec.purchase_line_id.product_qty - rec.purchase_line_id.done_packing_qty
            rec.sale_order_qty = sale_order_qty
            rec.purchase_order_qty = purchase_order_qty

    @api.depends('purchase_order_qty', 'sale_order_qty', 'packing_qty')
    def _compute_picking_state(self):
        for rec in self:
            order_total = 0.0
            if rec.packing_lists_id and rec.packing_lists_id.type == 'delivery':
                order_total = rec.sale_order_qty or 0.0
            else:
                order_total = rec.purchase_order_qty or 0.0

            if rec.packing_qty <= 0:
                rec.picking_state = 'draft'
            elif rec.packing_qty >= order_total and order_total > 0:
                rec.picking_state = 'full'
            else:
                rec.picking_state = 'partial'

    @api.onchange('product_id')
    def _onchange_product_id(self):
        for rec in self:
            if rec.product_id:
                rec.uom_id = rec.product_id.uom_id.id
                rec.product_description = rec.product_id.name
                rec.net_weight = rec.product_id.weight or 0.0
                rec.gross_weight = (rec.product_id.weight or 0.0) * 1.1  # Example

    # @api.constrains('packing_qty', 'generate_qty')
    # def _check_generate_qty(self):
    #     for rec in self:
    #         if rec.packing_qty < 0:
    #             raise ValidationError(_('Packed quantity cannot be negative.'))
    #         # Determine order_total depending on parent type
    #         # order_total = rec.purchase_order_qty if (
    #         #         rec.packing_lists_id and rec.packing_lists_id.type == 'receipt') else rec.sale_order_qty
    #         order_total = rec.purchase_line_id.base_qty if (
    #                 rec.packing_lists_id and rec.packing_lists_id.type == 'receipt') else rec.sale_line_id.base_qty
    #         order_total = order_total or 0.0
    #         if rec.base_qty > order_total:
    #             raise ValidationError(_('Packed quantity cannot exceed ordered quantity.'))
    #         # Ensure generating does not exceed packed quantity + existing processed qty
    #         if rec.packing_lists_id and rec.packing_lists_id.type == 'receipt':
    #             if (rec.receipted_qty or 0.0) + (rec.generate_qty or 0.0) > (rec.packing_qty or 0.0):
    #                 raise ValidationError(_('Receipt quantity cannot exceed packed quantity.'))
    #         else:
    #             if (rec.delivered_qty or 0.0) + (rec.generate_qty or 0.0) > (rec.packing_qty or 0.0):
    #                 raise ValidationError(_('Delivery quantity cannot exceed packed quantity.'))

    def get_pack_qty(self):
        for rec in self:
            total_packed = 0.0
            if rec.packing_lists_id.type == 'receipt' and rec.purchase_line_id:
                po_line = rec.purchase_line_id

                total_packed = sum(
                    l.base_qty for l in self.env['packing.lists.line'].search([
                        ('purchase_line_id', '=', po_line.id),
                        ('id', '!=', rec.id),
                        ('packing_lists_id.state', '!=', 'cancel')
                    ])
                )

            if rec.packing_lists_id.type == 'delivery' and rec.sale_line_id:
                so_line = rec.sale_line_id
                # total_packed = sum(
                #     l.packing_qty for l in self.env['packing.lists.line'].search([
                #         ('sale_line_id', '=', so_line.id),
                #         ('id', '!=', rec.id),
                #         ('packing_lists_id.state', '!=', 'cancel')
                #     ])
                # ) + rec.packing_qty
                total_packed = sum(
                    l.base_qty for l in self.env['packing.lists.line'].search([
                        ('sale_line_id', '=', so_line.id),
                        ('id', '!=', rec.id),
                        ('packing_lists_id.state', '!=', 'cancel')
                    ])
                )
            return total_packed

    def action_call_lot(self):
        return {
            "type": "ir.actions.act_window",
            "name": _("Initialize Lot"),
            "res_model": "packing.lists.line",
            "view_mode": "form",
            "res_id": self.id,
            "context": {'type': self.packing_lists_id.type},
            "target": "new",
            "views": [
                (
                    self.env.ref(
                        "stock_packing_lists.view_packing_lists_line_lot_wizard"
                    ).id,
                    "form",
                )
            ],
        }

    # @api.constrains('packing_qty')
    # def _check_total_packing_qty(self):
    #     for rec in self:
    #         if not rec.packing_lists_id:
    #             continue
    #
    #         # Handle Receipt (PO flow)
    #         if rec.packing_lists_id.type == 'receipt' and rec.purchase_line_id:
    #             po_line = rec.purchase_line_id
    #             # total_packed = sum(
    #             #     l.packing_qty for l in self.env['packing.lists.line'].search([
    #             #         ('purchase_line_id', '=', po_line.id),
    #             #         ('id', '!=', rec.id),
    #             #         ('packing_lists_id.state', '!=', 'cancel')
    #             #     ])
    #             # ) + rec.packing_qty
    #             total_packed = sum(
    #                 l.base_qty for l in self.env['packing.lists.line'].search([
    #                     ('purchase_line_id', '=', po_line.id),
    #                     ('id', '!=', rec.id),
    #                     ('packing_lists_id.state', '!=', 'cancel')
    #                 ])
    #             ) + rec.base_qty
    #
    #             # if total_packed > po_line.product_qty:
    #             if total_packed > po_line.base_qty:
    #                 raise ValidationError(_(
    #                     "Total packed qty for product '%s' in PO %s exceeds ordered qty.\n"
    #                     "Ordered: %s, Already Packed: %s, Current Packed is: %s"
    #                 ) % (rec.product_id.display_name, po_line.order_id.name,
    #                      po_line.product_qty, total_packed - rec.packing_qty, rec.packing_qty))
    #
    #         # Handle Delivery (SO flow)
    #         if rec.packing_lists_id.type == 'delivery' and rec.sale_line_id:
    #             so_line = rec.sale_line_id
    #             # total_packed = sum(
    #             #     l.packing_qty for l in self.env['packing.lists.line'].search([
    #             #         ('sale_line_id', '=', so_line.id),
    #             #         ('id', '!=', rec.id),
    #             #         ('packing_lists_id.state', '!=', 'cancel')
    #             #     ])
    #             # ) + rec.packing_qty
    #             total_packed = sum(
    #                 l.base_qty for l in self.env['packing.lists.line'].search([
    #                     ('sale_line_id', '=', so_line.id),
    #                     ('id', '!=', rec.id),
    #                     ('packing_lists_id.state', '!=', 'cancel')
    #                 ])
    #             ) + rec.base_qty
    #
    #             # if total_packed > so_line.product_uom_qty:
    #             if total_packed > so_line.base_qty:
    #                 raise ValidationError(_(
    #                     "Total packed qty for product '%s' in SO %s exceeds ordered qty.\n"
    #                     "Ordered: %s, Already Packed: %s, Current Shipping Note: %s"
    #                 ) % (rec.product_id.display_name, so_line.order_id.name,
    #                      so_line.product_uom_qty, total_packed - rec.packing_qty, rec.packing_qty))


class PackingListsLot(models.Model):
    _name = 'packing.lists.lot'
    _description = "Packing Lists Lot"

    line_id = fields.Many2one('packing.lists.line', string="Line")
    location_id = fields.Many2one('stock.location', string="Source Location", related='line_id.location_id')
    lot = fields.Char(string="Lot")
    lot_ids = fields.Many2many('stock.lot', string='Lots')
    product_id = fields.Many2one('product.product', string='Product', required=True, related='line_id.product_id')
    uom_id = fields.Many2one('uom.uom', string='UOM', required=True, related='line_id.uom_id')
    quantity = fields.Float(string='Quantity', digits='Product Unit of Measure', default=0.0)
    show_lot = fields.Boolean(string="Show Lot", related='line_id.show_lot')
    quant_id = fields.Many2one('stock.quant', string="Lot",
                               domain="[('product_id','=',product_id), ('location_id','=',location_id), ('quantity', '>', 0.0), ('lot_id','in',available_lot_ids)]")
    reserve_lot_ids = fields.Many2many('stock.lot', 'filter_reserve_lot_rel', 'reserve_id', 'lot_id',
                                       string="Lot Serial", related='line_id.reserve_lot_ids')
    available_lot_ids = fields.Many2many('stock.lot', 'filter_available_lot_rel', 'available_id', 'lot_id',
                                         string="Available Lot Serial", related='line_id.available_lot_ids')
    actual_done_qty = fields.Float(
        string='Actual Done Qty',
        compute='_compute_actual_done_qty',
        digits='Product Unit of Measure',
    )
    total_meter = fields.Float(string='Total Meter', digits='Product Unit of Measure', default=0.0)
    meter_pr_mt = fields.Float(string='Meter/MT', digits='Product Unit of Measure', default=0.0)
    total_ft = fields.Float(string='Total Ft', digits='Product Unit of Measure', default=0.0)
    ft_per_mt = fields.Float(string='Ft/MT', digits='Product Unit of Measure', default=0.0)

    @api.depends(
        'lot',
        'quant_id.lot_id',
        'uom_id',
        'line_id.packing_lists_id.type',
        'line_id.stock_move_ids.state',
        'line_id.stock_move_ids.picking_id.state',
        'line_id.stock_move_ids.location_id.usage',
        'line_id.stock_move_ids.location_dest_id.usage',
        'line_id.stock_move_ids.move_line_ids.quantity',
        'line_id.stock_move_ids.move_line_ids.product_uom_id',
        'line_id.stock_move_ids.move_line_ids.lot_id',
        'line_id.stock_move_ids.move_line_ids.lot_name',
        'line_id.stock_move_ids.returned_move_ids.state',
        'line_id.stock_move_ids.returned_move_ids.picking_id.state',
        'line_id.stock_move_ids.returned_move_ids.location_id.usage',
        'line_id.stock_move_ids.returned_move_ids.location_dest_id.usage',
        'line_id.stock_move_ids.returned_move_ids.move_line_ids.quantity',
        'line_id.stock_move_ids.returned_move_ids.move_line_ids.product_uom_id',
        'line_id.stock_move_ids.returned_move_ids.move_line_ids.lot_id',
        'line_id.stock_move_ids.returned_move_ids.move_line_ids.lot_name',
    )
    def _compute_actual_done_qty(self):
        for lot_line in self:
            quantity = 0.0
            lot_name = lot_line.quant_id.lot_id.name or lot_line.lot
            stock_moves = lot_line.line_id._get_actual_done_stock_moves()
            stock_move_lines = stock_moves.move_line_ids.filtered(
                lambda move_line: lot_name
                                  and (move_line.lot_id.name or move_line.lot_name) == lot_name
            )
            for move_line in stock_move_lines:
                sign = lot_line.line_id._get_actual_done_move_sign(move_line.move_id)
                if sign and move_line.product_uom_id and lot_line.uom_id:
                    quantity += sign * move_line.product_uom_id._compute_quantity(
                        move_line.quantity,
                        lot_line.uom_id,
                        rounding_method='HALF-UP',
                    )
            lot_line.actual_done_qty = quantity

    @api.onchange('quant_id')
    def onchange_quant_id(self):
        self.quantity = self.product_id.uom_id._compute_quantity(self.quant_id.available_quantity, self.uom_id,
                                                                 rounding_method='HALF-UP')

    @api.constrains('quant_id', 'quantity', 'uom_id')
    def check_quantity(self):
        for rec in self:
            if rec.quantity <= 0.0:
                raise ValidationError('Quantity must be greater than 0')
            if rec.quant_id and rec.product_id and rec.uom_id and rec.quantity:
                qty = rec.uom_id._compute_quantity(rec.quantity, rec.product_id.uom_id, rounding_method='HALF-UP')
                if qty > rec.quant_id.available_quantity:
                    raise ValidationError('Not Available Quantity Remain.')
