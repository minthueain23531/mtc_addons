from odoo import models, fields, api, _
from odoo.exceptions import ValidationError, UserError
from datetime import date, datetime,timedelta
from odoo.addons.dynamic_sequence_by_model.dynamic_sequence_by_model import (
    get_dynamic_sequence,
)



class StockSaleReturn(models.Model):
    _name = 'stock.sale.return'
    _description = 'Sale Return Form'
    _inherit = ['mail.thread', 'mail.activity.mixin','report.helper.mixin']
    _order = 'name desc'

    name = fields.Char(string='Return Reference', required=True, copy=False, readonly=True, default='New')
    state = fields.Selection([
        ('draft', 'Draft'),
        ('submitted', 'Submitted'),
        ('approved', 'Approved'),
        ('returned', 'Returned')
    ], string='Status', default='draft', tracking=True)

    so_id = fields.Many2one('sale.order', string='Sales Order', domain="[('state', 'in', ['sale'])]",
                            tracking=True)
    picking_ids = fields.Many2many(
        'stock.picking',
        string='Pickings',
        domain="[('sale_id', '=', so_id), ('picking_type_code', '=', 'outgoing'), ('state', '=', 'done')]",
        tracking=True
    )

    return_line_ids = fields.One2many(
        'stock.sale.return.line',
        'return_id',
        string='Return Lines',
    )
    returned_picking_ids = fields.Many2many('stock.picking', compute='_compute_returned_pickings',
                                            string='Returned Pickings', readonly=True)
    company_id = fields.Many2one('res.company', string='Company', default=lambda self: self.env.user.company_id)
    credit_note_ids = fields.Many2many(
        'account.move',
        compute='_compute_credit_notes',
        string='Credit Notes'
    )

    credit_note_count = fields.Integer(
        compute='_compute_credit_notes',
        string='Credit Note Count'
    )
    reason = fields.Text('Reason')
    branch_id = fields.Many2one(
        'res.branch',
        string='Branch',
        compute='_compute_so_related_fields',
        store=True,
        readonly=True
    )
    order_type = fields.Many2one(
        'order.type',
        string='Order Type',
        compute='_compute_so_related_fields',
        store=True,
        readonly=True
    )
    remark = fields.Char(string='Remark',store=True)
    sap_no_ref = fields.Char(string="SAP No Reference")


    @api.depends('so_id')
    def _compute_so_related_fields(self):
        for rec in self:
            if rec.so_id:
                rec.branch_id = rec.so_id.branch_id
                rec.order_type = rec.so_id.order_type.id
            else:
                rec.branch_id = False
                rec.order_type = False

    @api.depends('returned_picking_ids')
    def _compute_credit_notes(self):
        for record in self:
            credit_notes = self.env['account.move'].search([
                ('stock_picking_id', 'in', record.returned_picking_ids.ids),
                ('move_type', '=', 'out_refund'),
            ])
            record.credit_note_ids = credit_notes
            record.credit_note_count = len(credit_notes)

    @api.depends('return_line_ids.returned_picking_ids')
    def _compute_returned_pickings(self):
        for record in self:
            record.returned_picking_ids = record.return_line_ids.mapped('returned_picking_ids')

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('name', 'New') == 'New':
                if vals.get('so_id'):
                    sale_order = self.env['sale.order'].browse(vals['so_id'])
                    short_code = 'A' if sale_order.tax_type == 'tax' else 'B'
                    vals['name'] = (
                            get_dynamic_sequence(self, "SOR", short_code)
                            or _("New")
                    )
                else:
                    vals['name'] = (
                            self.env['ir.sequence'].next_by_code('stock.sale.return')
                            or '/'
                    )
        picking_vals_map = {}
        for i, vals in enumerate(vals_list):
            if 'picking_ids' in vals:
                picking_vals_map[i] = vals.pop('picking_ids')

        records = super(StockSaleReturn, self).create(vals_list)

        for i, record in enumerate(records):
            if i in picking_vals_map:
                record.write({
                    'picking_ids': picking_vals_map[i],
                })

        return records

    def write(self, vals):
        return super(StockSaleReturn, self).write(vals)

    # @api.onchange('picking_ids')
    # def _onchange_picking_ids(self):
    #     lines = []
    #     for picking in self.picking_ids:
    #         for move in picking.move_ids_without_package.filtered(lambda m: m.state == 'done'):
    #             lines.append((0, 0, {
    #                 'picking_id': picking.id,
    #                 'product_id': move.product_id.id,
    #                 'description': move.name or move.product_id.name,
    #                 'quantity': move.quantity,
    #                 'uom_id': move.product_uom.id,
    #                 'effective_date': picking.date_done or fields.Date.context_today(self),
    #                 'cost': move.price_unit,
    #             }))
    #     self.return_line_ids = [(5, 0, 0)] + lines

    # def _update_return_lines_from_pickings(self):
    #     for record in self:
    #         lines = []
    #
    #         for picking in record.picking_ids:
    #             for move in picking.move_ids_without_package.filtered(
    #                     lambda m: m.state == 'done'
    #             ):
    #                 move_lines = move.move_line_ids.filtered(
    #                     lambda ml: ml.state == 'done'
    #                 )
    #
    #                 # If the move has lot/serial lines
    #                 for move_line in move_lines:
    #                     lines.append((0, 0, {
    #                         'picking_id': picking.id,
    #                         'product_id': move.product_id.id,
    #                         'description': move.name or move.product_id.name,
    #                         'quantity': move_line.qty_done,
    #                         'uom_id': move.product_uom.id,
    #                         'effective_date': (
    #                                 picking.date_done
    #                                 or fields.Date.context_today(record)
    #                         ),
    #                         'cost': (
    #                             move.sale_line_id.price_unit
    #                             if move.sale_line_id else 0.0
    #                         ),
    #                         'ref_stock_move_id': move.id,
    #                         'lot_id': move_line.lot_id.id,
    #                     }))
    #
    #         record.return_line_ids = [(5, 0, 0)] + lines

    def action_submit(self):
        if not any(line.return_qty > 0 for line in self.return_line_ids):
            raise ValidationError(_("Please enter a return quantity for at least one product before submitting."))
        self.write({'state': 'submitted'})

    def action_approve(self):
        self.write({'state': 'approved'})

    # def action_return_so(self):
    #     self.ensure_one()
    #     if not self.picking_ids:
    #         raise ValidationError(_("Please select at least one delivery picking."))
    #
    #     return_lines = self.return_line_ids.filtered(lambda l: l.return_qty > 0)
    #     if not return_lines:
    #         raise ValidationError(_("Please specify return quantities for at least one product."))
    #
    #     returned_picking_ids = []
    #
    #     for picking in self.picking_ids:
    #         picking_lines = return_lines.filtered(lambda l: l.picking_id == picking)
    #         if not picking_lines:
    #             continue
    #
    #         move_vals_list = []
    #         for line in picking_lines:
    #             original_move = picking.move_ids_without_package.filtered(
    #                 lambda m: m.product_id == line.product_id and m.state == 'done'
    #             )
    #             if original_move:
    #                 move_vals_list.append({
    #                     'name': _('RETURN: %s') % original_move[0].name,
    #                     'product_id': line.product_id.id,
    #                     'product_uom_qty': line.return_qty,
    #                     'product_uom': line.uom_id.id,
    #                     'location_id': picking.location_dest_id.id,
    #                     'location_dest_id': picking.location_id.id,
    #                     'picking_id': False,
    #                     'sale_line_id': original_move[0].sale_line_id.id,
    #                     'price_unit': line.cost,
    #                     'to_refund': True,
    #                     'origin_returned_move_id': original_move[0].id,
    #                 })
    #
    #         if not move_vals_list:
    #             continue
    #
    #         return_picking = self.env['stock.picking'].create({
    #             'move_ids_without_package': [(0, 0, mv) for mv in move_vals_list],
    #             'location_id': picking.location_dest_id.id,
    #             'location_dest_id': picking.location_id.id,
    #             'stock_sale_return_id': self.id,
    #             'picking_type_id': picking.picking_type_id.return_picking_type_id.id or picking.picking_type_id.id,
    #             'origin': _('Return of %s') % picking.name,
    #             'partner_id': picking.partner_id.id,
    #         })
    #
    #         return_picking.action_confirm()
    #         return_picking.action_assign()
    #
    #         picking_lines.write({
    #             'returned_picking_ids': [(4, return_picking.id)],
    #             'return_picking_id': return_picking.id,
    #         })
    #
    #         returned_picking_ids.append(return_picking.id)
    #
    #     if not returned_picking_ids:
    #         raise ValidationError(_("No return pickings were created. Please check your return quantities."))
    #
    #     self.write({'state': 'returned'})
    #
    #     return {
    #         'type': 'ir.actions.act_window',
    #         'name': _('Returned Pickings'),
    #         'view_mode': 'list,form',
    #         'res_model': 'stock.picking',
    #         'domain': [('id', 'in', returned_picking_ids)],
    #         'target': 'current',
    #     }
    def action_return_so(self):
        self.ensure_one()

        if not self.picking_ids:
            raise ValidationError(_("Please select at least one picking."))

        if not any(line.return_qty > 0 for line in self.return_line_ids):
            raise ValidationError(_("Please enter a return quantity for at least one product."))

        returned_picking_ids = []
        StockPicking = self.env['stock.picking']
        StockMove = self.env['stock.move']

        for picking in self.picking_ids:
            return_line_ids = self.return_line_ids.filtered(
                lambda l: l.picking_id == picking
            )
            if return_line_ids:
                return_type = picking.picking_type_id.return_picking_type_id
                location_id = picking.location_dest_id.id
                location_dest_id = (return_type.default_location_dest_id.id
                                    if return_type and return_type.code == 'incoming'
                                    else picking.location_id.id)

                new_picking = StockPicking.create({
                    'partner_id': picking.partner_id.id,
                    'picking_type_id': return_type.id if return_type else picking.picking_type_id.id,
                    'location_id': location_id,
                    'location_dest_id': location_dest_id,
                    'origin': _('Return of %s') % (picking.name),
                    'stock_sale_return_id': self.id,
                    'res_branch_id': self.branch_id.id,
                    'order_type_id': picking.order_type_id.id,
                    'note':self.remark,
                })
                for line in return_line_ids:
                    original_move = picking.move_ids_without_package.filtered(
                        lambda m: m.product_id == line.product_id and m.state == 'done'
                    )
                    move_vals = {
                        'name': _('Return: %s') % (original_move[:1].name or line.product_id.display_name),
                        'product_id': line.product_id.id,
                        'remark': line.remark or self.remark,
                        'product_uom_qty': line.return_qty,
                        'product_uom': line.uom_id.id,
                        'location_id': location_id,
                        'location_dest_id': location_dest_id,
                        'picking_id': new_picking.id,
                        'sale_line_id': original_move[:1].sale_line_id.id,
                        'origin_returned_move_id': original_move[:1].id if original_move else False,
                        'to_refund': True,
                        'price_unit': line.cost,
                    }
                    new_move = StockMove.create(move_vals)

                    # Carry Lot/Serial information from original move lines
                    remaining_qty = line.return_qty

                    original_move_lines = original_move.move_line_ids.filtered(
                        lambda ml: ml.state == 'done' and ml.lot_id
                    )

                    for original_ml in original_move_lines:
                        if remaining_qty <= 0:
                            break

                        qty = min(original_ml.qty_done, remaining_qty)

                        self.env['stock.move.line'].create({
                            'move_id': new_move.id,
                            'picking_id': new_picking.id,
                            'product_id': line.product_id.id,
                            'product_uom_id': new_move.product_uom.id,
                            'qty_done': qty,
                            'location_id': location_id,
                            'location_dest_id': location_dest_id,
                            'lot_id': original_ml.lot_id.id,
                            'total_meter':original_ml.lot_id.total_meter,
                            'meter_pr_mt':original_ml.lot_id.meter_pr_mt,
                            'total_ft':original_ml.lot_id.total_ft,
                            'ft_per_mt':original_ml.lot_id.ft_per_mt,
                        })

                        remaining_qty -= qty
                new_picking.action_confirm()
                new_picking.action_assign()
                # Refresh lot snapshots when the optional snapshot module is
                # installed.  It must remain optional to avoid a dependency
                # cycle with the UOM-control modules.
                if self.env.registry.get('stock.lot.qty.snapshot'):
                    new_picking.move_ids_without_package._sync_lot_qty_snapshots()
                if new_picking:
                    returned_picking_ids.append(new_picking.id)

                    # Link return lines to the created picking
                    self.return_line_ids.filtered(
                        lambda l: l.picking_id == picking and l.return_qty > 0
                    ).write({
                        'returned_picking_ids': [(4, new_picking.id)],
                        'return_picking_id': new_picking.id,
                    })

        if not returned_picking_ids:
            raise ValidationError(_("No return pickings were created."))

        self.write({'state': 'returned'})

        return {
            'type': 'ir.actions.act_window',
            'name': _('Returned Pickings'),
            'view_mode': 'list,form',
            'res_model': 'stock.picking',
            'domain': [('id', 'in', returned_picking_ids)],
            'target': 'current',
        }

    def action_create_credit_note(self):
        self.ensure_one()
        if self.state != 'returned':
            raise ValidationError(_("You can only create credit notes after products have been returned."))

        if not self.return_line_ids.filtered(lambda l: l.return_picking_id and l.return_qty > 0):
            raise ValidationError(_("No returned lines found with quantity greater than zero."))

        if not self.so_id:
            raise ValidationError(_("No Sale Order linked to this return."))

        AccountMove = self.env['account.move'].with_context(
            default_move_type='out_refund',
            default_company_id=self.company_id.id,
        )

        created_credits = self.env['account.move']

        # Group return lines by return picking
        picking_lines = {}
        for line in self.return_line_ids.filtered(lambda l: l.return_picking_id and l.return_qty > 0):
            picking_id = line.return_picking_id.id
            if picking_id not in picking_lines:
                picking_lines[picking_id] = []
            picking_lines[picking_id].append(line)

        for picking_id, lines in picking_lines.items():
            picking = self.env['stock.picking'].browse(picking_id)

            invoice_lines = []

            for line in lines:
                account = line.product_id.product_tmpl_id.get_product_accounts()['income']
                if not account:
                    raise ValidationError(_(
                        "Please configure an income account for product %s or its category.") % line.product_id.name)

                so_line = self.so_id.order_line.filtered(lambda sl: sl.product_id == line.product_id)
                taxes = so_line.tax_id if so_line else line.product_id.taxes_id
                quantity = line.uom_id._compute_quantity(line.return_qty, line.ref_stock_move_id.sale_line_id.product_uom, rounding_method='HALF-UP') if line.ref_stock_move_id.sale_line_id else line.return_qty

                invoice_lines.append((0, 0, {
                    'product_id': line.product_id.id,
                    'name': _('Return: %s') % line.description,
                    'quantity': quantity,
                    'product_uom_id': line.ref_stock_move_id.sale_line_id.product_uom.id if line.ref_stock_move_id.sale_line_id else line.uom_id.id,
                    'price_unit': line.cost,
                    'account_id': account.id,
                    'tax_ids': [(6, 0, taxes.filtered(lambda t: t.company_id == self.company_id).ids)],
                    # 'sale_line_ids': [(6, 0, [so_line.id])] if so_line else [],
                    'sale_line_ids': [(6, 0, so_line.ids)] if so_line else [],
                    'remark': line.remark or self.remark,
                    'return_lot_id': line.lot_id.id if line.lot_id else False,

                }))

            if not invoice_lines:
                continue

            credit_note = AccountMove.create({
                'move_type': 'out_refund',
                'partner_id': self.so_id.partner_id.id,
                'tax_type': self.so_id.tax_type,
                'invoice_origin': f"{self.name} ({picking.name})",
                'ref': _('Credit Note for %s - %s') % (self.so_id.name, picking.name),
                'invoice_line_ids': invoice_lines,
                'invoice_date': fields.Date.context_today(self),
                'currency_id': self.so_id.currency_id.id,
                'ref_picking_ids': [(6, 0, [picking.id])],
                'order_type_id': self.so_id.order_type.id,
                'res_branch_id': picking.res_branch_id.id,
                'sales_types_id': self.so_id.sales_types_id.id,
                'narration':self.remark,
            })

            created_credits += credit_note

        if not created_credits:
            raise ValidationError(_("No credit notes were created. Please check return lines and quantities."))

        return {
            'type': 'ir.actions.act_window',
            'name': _('Credit Notes'),
            'view_mode': 'list,form',
            'res_model': 'account.move',
            'domain': [('id', 'in', created_credits.ids)],
            'target': 'current',
        }

    def action_view_return_pickings(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': _('Returned Pickings'),
            'view_mode': 'list,form',
            'res_model': 'stock.picking',
            'domain': [('id', 'in', self.returned_picking_ids.ids)],
            'target': 'current',
        }

    def action_view_credit_notes(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': 'Refund Bills',
            'res_model': 'account.move',
            'view_mode': 'list,form',
            'domain': [('id', 'in', self.credit_note_ids.ids)],
            'context': {
                'create': False,
                'default_move_type': 'in_refund',
                'default_invoice_origin': self.name
            }
        }

    # for report_py3o
    def get_print_time(self):
        utc_now = datetime.utcnow()
        real_time = utc_now + timedelta(hours=6, minutes=30)
        return real_time.strftime("%H:%M:%S")

    def get_pickings(self):
        pickings = self.picking_ids.mapped('name')
        return ', '.join(pickings) if pickings else ''


class StockSaleReturnLine(models.Model):
    _name = 'stock.sale.return.line'
    _description = 'Sale Return Line'

    return_id = fields.Many2one('stock.sale.return', string='Return Reference', ondelete='cascade')
    picking_id = fields.Many2one('stock.picking', string='Delivery Picking')
    return_picking_id = fields.Many2one('stock.picking', string='Return Picking', readonly=True)
    product_code = fields.Char(
        string="Product Code",
        related='product_id.default_code',
        store=True
    )
    product_id = fields.Many2one('product.product', string='Product')
    description = fields.Char(string='Description')
    quantity = fields.Float(string='Delivered Quantity', digits="Product Unit of Measure")
    product_uom_category_id = fields.Many2one(related="product_id.uom_id.category_id")
    uom_id = fields.Many2one('uom.uom', string='UOM', domain="[('category_id', '=', product_uom_category_id)]")
    cost = fields.Float(string='Unit Price')
    effective_date = fields.Date(string='Effective Date')
    return_qty = fields.Float(string='Return Quantity', digits="Product Unit of Measure")
    returned_picking_ids = fields.Many2many(
        'stock.picking',
        string='Returned Pickings',
        readonly=True
    )
    base_uom = fields.Char('Base UOM',  store=True)
    balance = fields.Float('Balance (Base)', compute='compute_balance', digits="Product Unit of Measure")
    ref_stock_move_id = fields.Many2one('stock.move', string="Ref Move")
    remark = fields.Char(string='Remark',store=True)
    lot_id = fields.Many2one('stock.lot', string='Lot/Serial')

    # @api.constrains('uom_id', 'return_qty')
    # def check_availability(self):
    #     for rec in self:
    #         if rec.uom_id and rec.return_qty > 0.0:
    #             if rec.base_qty > rec.balance:
    #                 raise ValidationError('Insufficient Return Action')

    def compute_balance(self):
        for rec in self:
            move_id = rec.ref_stock_move_id
            qty = 0.0
            to_compute = self.env['stock.move']

            if move_id:
                to_compute += move_id

                def get_rel_ids(move):
                    nonlocal to_compute   # IMPORTANT FIX

                    line_ids = self.env['stock.move'].search([
                        ('sale_line_id', '=', move.sale_line_id.id),
                        ('state', '!=', 'cancel'),
                        ('partner_id', '!=', None),
                        ('origin_returned_move_id', '=', move.id)
                    ])

                    to_compute += line_ids

                    # recursive calls
                    for m in line_ids:
                        get_rel_ids(m)

                # call recursive function
                get_rel_ids(move_id)

                # compute qty
                for line in to_compute:
                    if line.location_id == move_id.location_id:
                        qty += line.base_qty
                    else:
                        qty -= line.base_qty

            rec.balance = qty

    # @api.constrains('quantity', 'return_qty')
    # def check_quantity(self):
    #     for rec in self:
    #         if rec.return_qty > 0.0:
    #             if rec.return_qty > rec.quantity:
    #                 raise ValidationError(_('The quantity cannot be greater than the Deliver quantity.'))