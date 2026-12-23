from odoo import models, fields, api, _
from odoo.api import readonly
from odoo.exceptions import ValidationError, UserError
from datetime import date, datetime, timedelta
from odoo.addons.dynamic_sequence_by_model.dynamic_sequence_by_model import get_dynamic_sequence
from collections import defaultdict
from odoo.tools.float_utils import float_repr


class StockReturn(models.Model):
    _name = 'stock.return'
    _description = 'Stock Return Form'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'name desc'

    name = fields.Char(string='Return Reference', required=True, copy=False, readonly=True, default='New')
    state = fields.Selection([
        ('draft', 'Draft'),
        ('submitted', 'Submitted'),
        ('approved', 'Approved'),
        ('returned', 'Returned')
    ], string='Status', default='draft', tracking=True)

    po_id = fields.Many2one('purchase.order', string='Purchase Order', domain="[('state', 'in', ['purchase', 'done'])]",
                            tracking=True)
    picking_ids = fields.Many2many(
        'stock.picking',
        string='Pickings',
        domain="[('purchase_id', '=', po_id), ('picking_type_code', '=', 'incoming'), ('state', '=', 'done')]",
        tracking=True
    )

    return_line_ids = fields.One2many(
        'stock.return.line',
        'return_id',
        string='Return Lines',
        readonly=False
    )
    returned_picking_ids = fields.Many2many(
        'stock.picking',
        string='Returned Pickings',
        readonly=True,
        compute='_compute_returned_pickings'
    )
    company_id = fields.Many2one('res.company', string='Company', default=lambda self: self.env.user.company_id)
    refund_bill_ids = fields.Many2many(
        'account.move',
        compute='_compute_refund_bills',
        string='Refund Bills'
    )
    date = fields.Date(string='Date', default=fields.Datetime.now)
    partner_id = fields.Many2one('res.partner', string="Vendor", related='po_id.partner_id', store=True, readonly=True)
    remark = fields.Char(string='Reason for Return', required=True)
    partner_ref = fields.Char(
        string='Vendor Reference',
        compute='_compute_po_related_fields',
        store=True,
        readonly=True
    )
    reference_date = fields.Date(
        string='Reference Date',
        compute='_compute_po_related_fields',
        store=True,
        readonly=True
    )
    order_type = fields.Many2one(
        'order.type',
        string='Order Type',
        compute='_compute_po_related_fields',
        store=True,
        readonly=True
    )
    reference_no = fields.Char(
        string='Reference No',
        compute='_compute_po_related_fields',
        store=True,
        readonly=True
    )
    branch_id = fields.Many2one(
        'res.branch',
        string='Branch',
        compute='_compute_po_related_fields',
        store=True,
        readonly=True
    )

    currency_id = fields.Many2one('res.currency', string='Currency', related='po_id.currency_id', readonly=True)
    total = fields.Monetary(string='Total', compute='_compute_total', store=True,currency_field='currency_id')
    total_qty_by_uom = fields.Text(
        string="Doc Qty (total)",
        compute="_compute_total_qty_by_uom",
        readonly=True,
        store=False,
    )

    @api.depends("return_line_ids.return_qty", "return_line_ids.uom_id")
    def _compute_total_qty_by_uom(self):
        """
        Compute total quantities grouped by DOC UOM across all lines.
        """
        for record in self:
            totals = defaultdict(float)
            for line in record.return_line_ids:
                if line.uom_id:
                    totals[line.uom_id.display_name] += line.return_qty
            precision = self.env['decimal.precision'].precision_get('Product Unit of Measure')
            # Prepare a nice string to display
            record.total_qty_by_uom = ", ".join(
                [
                    f"{float_repr(return_qty, precision)} {uom_id}"
                    for uom_id, return_qty in totals.items()
                ]
            )

    @api.depends('return_line_ids.amount')
    def _compute_total(self):
        """Compute the total amount based on the amounts in return lines."""
        for record in self:
            record.total = sum(line.amount for line in record.return_line_ids)

    @api.depends('po_id')
    def _compute_po_related_fields(self):
        for rec in self:
            if rec.po_id:
                rec.branch_id = rec.po_id.branch_id
                rec.partner_ref = rec.po_id.partner_ref
                rec.order_type = rec.po_id.order_type
                rec.reference_date = rec.po_id.reference_date
                rec.reference_no = rec.po_id.reference_no
                rec.currency_id = rec.po_id.currency_id
            else:
                rec.branch_id = False
                rec.partner_ref = False
                rec.order_type = False
                rec.reference_date = False
                rec.reference_no = False
                rec.currency_id = False

    def _compute_refund_bills(self):
        for record in self:
            refund_bills = self.env['account.move'].search([
                ('stock_picking_id', 'in', record.returned_picking_ids.ids),
                ('move_type', '=', 'in_refund'),
            ])
            record.refund_bill_ids = refund_bills
            record.refund_bill_count = len(refund_bills)

    refund_bill_count = fields.Integer(
        compute='_compute_refund_bills',
        string='Refund Bill Count'
    )

    @api.depends('return_line_ids.returned_picking_ids')
    def _compute_returned_pickings(self):
        for record in self:
            record.returned_picking_ids = record.return_line_ids.mapped('returned_picking_ids')

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('name', 'New') == 'New' and vals.get('po_id'):
                purchase_order = self.env['purchase.order'].browse(vals['po_id'])
                short_code = purchase_order.requisition_id.purchase_sequence_type_id.short_code
                vals["name"] = get_dynamic_sequence(self, "POR", short_code) or _("New")
        records = super(StockReturn, self).create(vals_list)
        for rec in records:
            rec._update_return_lines_from_pickings()

        # Temporarily remove picking_ids to avoid automatic line creation
        # picking_vals = vals.pop('picking_ids', False)
        # record = super(StockReturn, self).create(vals)
        # if picking_vals:
        #     # First set the pickings
        #     record.write({'picking_ids': picking_vals})
        #     # Then trigger line creation
        #     record._update_return_lines_from_pickings()

        return records

    def action_submit(self):
        if not any(line.return_qty > 0 for line in self.return_line_ids):
            raise ValidationError(_("Please enter a return quantity for at least one product before submitting."))
        self.write({'state': 'submitted'})

    def action_approve(self):
        self.write({'state': 'approved'})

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
    #     if lines:
    #         self.return_line_ids = [(5, 0, 0)] + lines

    def write(self, vals):
        if 'picking_ids' in vals:
            res = super(StockReturn, self).write(vals)
            self._update_return_lines_from_pickings()
            return res

        return super(StockReturn, self).write(vals)

    def _update_return_lines_from_pickings(self):
        for record in self:
            if record.return_line_ids:
                # for line in record.return_line_ids:
                #     if line.return_qty:
                #         record.write({'return_line_ids': [(1, line.id, {'return_qty': line.return_qty})]})
                record.return_line_ids = [(5, 0, 0)]
            lines = []
            for picking in record.picking_ids:
                for move in picking.move_ids_without_package.filtered(lambda m: m.state == 'done'):
                    lines.append((0, 0, {
                        'picking_id': picking.id,
                        'product_id': move.product_id.id,
                        'description': move.name or move.product_id.name,
                        'quantity': move.quantity,
                        'uom_id': move.product_uom.id,
                        'effective_date': picking.date_done or fields.Date.context_today(self),
                        'cost': move.price_unit,
                        'ref_stock_move_id': move.id,
                    }))
            record.return_line_ids = [(5, 0, 0)] + lines

    # def action_return_po(self):
    #     self.ensure_one()
    #     if not self.picking_ids:
    #         raise ValidationError(_("Please select at least one picking."))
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
    #                     'purchase_line_id': original_move[0].purchase_line_id.id,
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
    #             'stock_return_id': self.id,
    #             'picking_type_id': picking.picking_type_id.return_picking_type_id.id or picking.picking_type_id.id,
    #             'origin': _('Return of %s') % picking.name,
    #             'partner_id': picking.partner_id.id,
    #         })
    #
    #         return_picking.action_confirm()
    #         return_picking.action_assign()
    #
    #         # Link the return picking to the return lines
    #         picking_lines.write({
    #             'returned_picking_ids': [(4, return_picking.id)],
    #             'return_picking_id': return_picking.id,  # Set this!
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

    def action_return_po(self):
        self.ensure_one()

        if not self.picking_ids:
            raise ValidationError(_("Please select at least one picking."))

        if not any(line.return_qty > 0 for line in self.return_line_ids):
            raise ValidationError(_("Please enter a return quantity for at least one product."))

        returned_picking_ids = []
        StockPicking = self.env['stock.picking']
        StockMove = self.env['stock.move']
        StockMoveLine = self.env["stock.move.line"]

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
                    'purchase_id': picking.purchase_id.id,
                    'order_type_id': picking.order_type_id.id,
                    'res_branch_id': picking.res_branch_id.id,
                    'request_type': picking.request_type,
                    'stock_return_id': self.id,
                })
                for line in return_line_ids:
                    original_move = picking.move_ids_without_package.filtered(
                        lambda m: m.product_id == line.product_id and m.state == 'done'
                    )
                    move_vals = {
                        'name': _('Return: %s') % (original_move[:1].name or line.product_id.display_name),
                        'product_id': line.product_id.id,
                        'product_uom_qty': line.return_qty,
                        'product_uom': line.uom_id.id,
                        'location_id': location_id,
                        'location_dest_id': location_dest_id,
                        'picking_id': new_picking.id,
                        'origin_returned_move_id': original_move[:1].id if original_move else False,
                        'to_refund': True,
                        'purchase_line_id': original_move[:1].purchase_line_id.id if original_move and original_move[
                            :1].purchase_line_id else False,
                        'price_unit': line.cost,
                    }
                    new_move = StockMove.create(move_vals)
                    remaining_qty = line.return_qty

                    original_move_lines = original_move.move_line_ids.filtered(
                        lambda ml:
                        ml.state == "done"
                        and ml.lot_id
                    )

                    for original_ml in original_move_lines:

                        if remaining_qty <= 0:
                            break

                        qty = min(
                            original_ml.qty_done,
                            remaining_qty,
                        )

                        StockMoveLine.create({
                            "move_id": new_move.id,
                            "picking_id": new_picking.id,
                            "product_id": line.product_id.id,
                            "product_uom_id": new_move.product_uom.id,

                            "qty_done": qty,

                            "location_id": location_id,
                            "location_dest_id": location_dest_id,

                            # Original Lot
                            "lot_id": original_ml.lot_id.id,

                            # Carry custom Lot values
                            "total_meter": original_ml.lot_id.total_meter,
                            "meter_pr_mt": original_ml.lot_id.meter_pr_mt,
                            "total_ft": original_ml.lot_id.total_ft,
                            "ft_per_mt": original_ml.lot_id.ft_per_mt,
                        })

                        remaining_qty -= qty

                new_picking.action_confirm()
                new_picking.action_assign()
                returned_picking_ids.append(new_picking.id)

                # Link return lines to the created picking
                self.return_line_ids.filtered(
                    lambda l: l.picking_id == picking and l.return_qty > 0
                ).write({
                    'returned_picking_ids': [(4, new_picking.id)],
                    'return_picking_id': new_picking.id,
                })
            # wizard = self.env['stock.return.picking'].with_context(
            #     active_id=picking.id,
            #     active_ids=[picking.id],
            #     active_model='stock.picking'
            # ).create({
            #     'picking_id': picking.id,
            # })

            # Set quantities in wizard
            # for move_line in wizard.product_return_moves:
            #     matching_lines = self.return_line_ids.filtered(
            #         lambda l: l.picking_id == picking and
            #                   l.product_id == move_line.product_id
            #     )
            #     for ml in matching_lines:
            #         if ml.return_qty > 0:
            #             move_line.quantity = ml.return_qty
            #             break  # stop after first match

            # # Create return picking using Odoo's standard method
            # new_picking = wizard._create_return()
            # returned_picking_ids.append(new_picking.id)
            #
            # # Link return lines to the created picking
            # self.return_line_ids.filtered(
            #     lambda l: l.picking_id == picking and l.return_qty > 0
            # ).write({
            #     'returned_picking_ids': [(4, new_picking.id)],
            #     'return_picking_id': new_picking.id,
            # })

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

    def action_create_refund_bill(self):
        self.ensure_one()
        if self.state != 'returned':
            raise ValidationError(_("You can only create refund bills for returned items."))

        if not self.return_line_ids.filtered(lambda l: l.return_picking_id and l.return_qty > 0):
            raise ValidationError(_("No returned pickings found to create a refund bill."))

        if not self.po_id:
            raise ValidationError(_("No purchase order linked to this return."))

        AccountMove = self.env['account.move'].with_context(
            default_move_type='in_refund',
            default_company_id=self.company_id.id,
        )

        created_refunds = self.env['account.move']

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
                account = line.product_id.product_tmpl_id.get_product_accounts()['expense']
                if not account:
                    raise ValidationError(_(
                        "Please configure expense account for product %s or its category.") % line.product_id.name)

                po_line = self.po_id.order_line.filtered(lambda pl: pl.product_id == line.product_id)
                taxes = po_line.taxes_id if po_line else line.product_id.supplier_taxes_id

                invoice_lines.append((0, 0, {
                    'product_id': line.product_id.id,
                    'name': _('Return: %s') % line.description,
                    'quantity': line.return_qty,
                    'product_uom_id': line.uom_id.id,
                    'price_unit': line.cost,
                    'account_id': account.id,
                    'tax_ids': [(6, 0, taxes.filtered(lambda t: t.company_id == self.company_id).ids)],
                    'purchase_line_id': po_line.id if po_line else False,
                }))

            if not invoice_lines:
                continue

            refund_bill = AccountMove.create({
                'move_type': 'in_refund',
                'partner_id': self.po_id.partner_id.id,
                'invoice_origin': f"{self.name} ({picking.name})",
                'ref': _('Return Refund for %s - %s') % (self.po_id.name, picking.name),
                'invoice_line_ids': invoice_lines,
                'purchase_id': self.po_id.id,
                'currency_id': self.po_id.currency_id.id,
                'stock_picking_id': picking.id,  # <-- Only works if field is added to account.move
                'order_type_id': self.po_id.order_type.id,
                'res_branch_id': self.branch_id.id,
            })

            created_refunds += refund_bill

        if not created_refunds:
            raise ValidationError(_("No refund bills were created. Please check your return quantities."))

        return {
            'type': 'ir.actions.act_window',
            'name': _('Refund Bills'),
            'view_mode': 'list,form',
            'res_model': 'account.move',
            'domain': [('id', 'in', created_refunds.ids)],
            'target': 'current',
        }

    def action_view_refund_bills(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': 'Refund Bills',
            'res_model': 'account.move',
            'view_mode': 'list,form',
            'domain': [('id', 'in', self.refund_bill_ids.ids)],
            'context': {
                'create': False,
                'default_move_type': 'in_refund',
                'default_invoice_origin': self.name
            }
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


class StockReturnLine(models.Model):
    _name = 'stock.return.line'
    _description = 'Stock Return Line'

    return_id = fields.Many2one('stock.return', string='Return Reference', ondelete='cascade')
    picking_id = fields.Many2one('stock.picking', string='Picking')
    product_id = fields.Many2one('product.product', string='Product')
    product_code = fields.Char(
        string="Product Code",
        related='product_id.default_code',
        store=True
    )
    description = fields.Char(string='Description')
    quantity = fields.Float(string='Received Quantity', digits="Product Unit of Measure")
    product_uom_category_id = fields.Many2one(related="product_id.uom_id.category_id")
    uom_id = fields.Many2one('uom.uom', string='UOM', domain="[('category_id', '=', product_uom_category_id)]")
    cost = fields.Float(string='Unit Cost')
    effective_date = fields.Date(string='Effective Date')
    return_qty = fields.Float(string='Return Quantity', store=True, digits="Product Unit of Measure")
    returned_picking_ids = fields.Many2many(
        'stock.picking',
        string='Returned Pickings',
        readonly=True
    )
    return_picking_id = fields.Many2one('stock.picking', string='Return Picking', readonly=True)
    base_uom = fields.Char('Base UOM', compute='_compute_base_uom', store=True)
    balance = fields.Float('Balance (Base)', compute='compute_balance', digits="Product Unit of Measure")
    ref_stock_move_id = fields.Many2one('stock.move', string="Ref Move")
    amount = fields.Float(string="Amount", compute='_compute_amount', store=True)

    @api.depends('return_qty', 'cost')
    def _compute_amount(self):
        """Compute the amount for each line based on return quantity and unit cost."""
        for line in self:
            line.amount = line.return_qty * line.cost

    @api.constrains('uom_id', 'return_qty')
    def check_availability(self):
        for rec in self:
            if rec.uom_id and rec.return_qty > 0.0:
                if rec.base_qty > rec.balance:
                    raise ValidationError('Insufficient Return Action')

    def compute_balance(self):
        for rec in self:
            move_id = rec.ref_stock_move_id
            qty = 0.0
            to_compute = self.env['stock.move']

            if move_id:
                to_compute += move_id

                def get_rel_ids(move):
                    nonlocal to_compute  # IMPORTANT FIX

                    line_ids = self.env['stock.move'].search([
                        ('purchase_line_id', '=', move.purchase_line_id.id),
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

    @api.depends('uom_id', 'return_qty')
    def _compute_base_uom(self):
        for rec in self:
            amount = rec.uom_id._compute_quantity(rec.return_qty, rec.product_id.uom_id, rounding_method='HALF-UP')
            rec.base_uom = f"{amount} {rec.product_id.uom_id.display_name}"
