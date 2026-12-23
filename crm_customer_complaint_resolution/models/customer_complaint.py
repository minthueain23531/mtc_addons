from odoo import models, fields, api, _
from odoo.exceptions import UserError, ValidationError
from odoo.tools.float_utils import float_compare


class CustomerComplaint(models.Model):
    _name = "customer.complaint"
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _description = "Customer Complaint"

    _sql_constraints = [
        (
            'customer_complaint_name_unique',
            'unique(name)',
            'Customer Complaint number must be unique.',
        ),
    ]

    name = fields.Char(string='Name',required=True, readonly=True,copy=False,default='New')
    color = fields.Integer('Color Index', default=0)
    partner_id = fields.Many2one("res.partner", string='Customer Name')
    number_of_complain = fields.Float(string='Total Number of Complain')
    sale_order_id = fields.Many2one(
        'sale.order',
        string='Sale Order No',
        required=True,
        domain="[('partner_id', '=', partner_id), ('has_done_delivery', '=', True)]",
    )
    picking_ids = fields.Many2many(
        'stock.picking',
        string='Delivery Orders',
        required=True,
        domain="[('sale_id', '=', sale_order_id), ('state', '=', 'done')]",
    )
    inspection_date = fields.Date(string='Inspection Date')
    delivery_date = fields.Datetime(
        string='Delivery Date',
        related='sale_order_id.commitment_date',
        store=True,
        readonly=True,
    )
    company_id = fields.Many2one('res.company', string='Company', index=True, default=lambda self: self.env.company)
    employee_id = fields.Many2one('hr.employee', default=lambda self: self.env.user.employee_id)
    department_id = fields.Many2one('hr.department', string="Department", related='salesperson_id.department_id')
    complain_date = fields.Date(string='Complain Date')
    target_date = fields.Date(string='Target Date')
    complete_date = fields.Date(string='Complete Date')
    description = fields.Char(string='Description')
    root_cause_id = fields.Many2one('root.cause', string='Root-Cause')
    solution_id = fields.Many2one('complaint.solution', string='Solution')
    complaint_stage_id = fields.Many2one(
        'complaint.stage',
        string='Stage',
        tracking=True,
        index=True,
        group_expand='_group_expand_stages'
    )
    is_done_stage = fields.Boolean(
        string='Is Done Stage',
        related='complaint_stage_id.is_done',
        store=True,
        readonly=True,
    )
    line_ids = fields.One2many(
        "customer.complaint.line", "complaint_id", string="Lines", copy=True
    )
    remark = fields.Char(string="Remark")
    sale_team_id = fields.Many2one('crm.team', string="Sale Team", related='sale_order_id.team_id')
    salesperson_id = fields.Many2one(
        'hr.employee',
        string='Sale Person',
        related='sale_order_id.user_id.employee_id',
        store=True,
        readonly=True,
    )
    warehouse_id = fields.Many2one("stock.warehouse", string="Location", related='sale_order_id.warehouse_id')
    sale_return_ids = fields.One2many(
        'stock.sale.return',
        'complaint_id',
        string='Sale Returns',
    )
    hide_sale_return = fields.Boolean(string='Hide Sale Return')
    sale_return_count = fields.Integer(
        string='Sales Return Count',
        compute='_compute_sale_return_count',
    )

    @api.depends('sale_return_ids')
    def _compute_sale_return_count(self):
        for rec in self:
            rec.sale_return_count = len(rec.sale_return_ids)

    def action_view_sale_returns(self):
        self.ensure_one()

        action = {
            'type': 'ir.actions.act_window',
            'name': _('Sales Returns'),
            'res_model': 'stock.sale.return',
            'view_mode': 'list,form',
            'domain': [('complaint_id', '=', self.id)],
            'context': {
                'default_complaint_id': self.id,
                'default_so_id': self.sale_order_id.id,
                'default_picking_ids': [(6, 0, self.picking_ids.ids)],
            },
        }

        if len(self.sale_return_ids) == 1:
            action.update({
                'view_mode': 'form',
                'res_id': self.sale_return_ids.id,
            })

        return action



    def copy(self, default=None):
        default = dict(default or {})

        new_stage = self.env['complaint.stage'].search(
            [('name', '=ilike', 'New')],
            limit=1,
        )
        if new_stage:
            default['complaint_stage_id'] = new_stage.id
        else:
            default['complaint_stage_id'] = False
        default['complete_date'] = False
        default['name'] = 'New'
        default['complain_date'] = fields.Date.context_today(self)

        return super().copy(default)

    def _prepare_lines_from_pickings(self):
        """Prepare complaint lines from selected delivery orders."""
        self.ensure_one()
        lines = []

        for picking in self.picking_ids:
            for move in picking.move_ids_without_package.filtered(
                    lambda m: m.state == 'done'
            ):
                move_lines = move.move_line_ids

                for move_line in move_lines:
                    vals = {
                        'picking_id': picking.id,
                        'product_code': move.product_id.default_code or '',
                        'product_id': move.product_id.id,
                        'product_description': (
                                move.name or move.product_id.name
                        ),
                        'qty': move_line.quantity,
                        'product_uom': move_line.product_uom_id.id,
                        'quantity': move_line.quantity,
                        # 'base_uom_name': move.base_uom_name,
                        # 'base_qty': move.base_qty,
                        'ground_qty': move.ground_qty,
                        'unit_price': (
                            move.sale_line_id.price_unit
                            if move.sale_line_id
                            else 0.0
                        ),
                        'effective_date': (
                                picking.date_done
                                or fields.Date.context_today(self)
                        ),
                        'ref_stock_move_id': move.id,
                        'lot_id': move_line.lot_id.id,
                    }
                    lines.append((0, 0, vals))

        return lines

    @api.onchange('picking_ids')
    def _onchange_picking_ids(self):
        for record in self:
            record.line_ids = (
                    [(5, 0, 0)] + record._prepare_lines_from_pickings()
            )

    @api.constrains('inspection_date', 'complain_date', 'sale_order_id')
    def _check_dates(self):
        for rec in self:
            if rec.sale_order_id and rec.sale_order_id.date_order:
                order_date = rec.sale_order_id.date_order.date()  # convert datetime to date
                if rec.inspection_date and rec.inspection_date < order_date:
                    raise ValidationError("Inspection Date must be greater than Job Order Date.")
                if rec.complain_date and rec.complain_date < order_date:
                    raise ValidationError("Complain Date must be greater than Job Order Date.")

    @api.constrains('complaint_stage_id', 'solution_id')
    def _check_solution_required_on_done(self):
        for rec in self:
            if rec.complaint_stage_id and rec.complaint_stage_id.name.lower() == 'done' and not rec.solution_id:
                raise ValidationError(_("Solution is required when the complaint stage is Done."))

    @api.model
    def _group_expand_stages(self, stages, domain, order=None):
        return self.env['complaint.stage'].search([], order=order or 'sequence, id')

    @api.model_create_multi
    def create(self, vals_list):
        new_stage = self.env['complaint.stage'].search(
            [('assign_new_stage', '=', True)],
            limit=1,
        )

        for vals in vals_list:
            if not vals.get('name') or vals.get('name') == 'New':
                vals['name'] = (
                        self.env['ir.sequence'].next_by_code(
                            'customer.complaint'
                        ) or _('New')
                )

            if not vals.get('complain_date'):
                vals['complain_date'] = fields.Date.context_today(self)

            if new_stage:
                vals['complaint_stage_id'] = new_stage.id

        return super().create(vals_list)

    @api.onchange('partner_id')
    def _onchange_partner_id(self):
        for rec in self:
            if rec.partner_id:
                rec.number_of_complain = self.search_count([('partner_id', '=', rec.partner_id.id)])
            else:
                rec.number_of_complain = 0

    def write(self, vals):
        if 'complaint_stage_id' in vals:
            last_stage = self.env['complaint.stage'].search([], order="sequence desc", limit=1)
            for rec in self:
                if rec.complaint_stage_id:
                    old_stage = rec.complaint_stage_id.sequence
                    new_stage = self.env['complaint.stage'].browse(vals['complaint_stage_id']).sequence

                    # Restrict backward move
                    if new_stage < old_stage:
                        raise UserError(_("You cannot move the complaint stage backwards!"))

                    # Restrict skipping stages
                    if abs(new_stage - old_stage) > 1:
                        raise UserError(_("You cannot skip more than one stage at a time!"))

                # ✅ Auto set complete_date when reaching the last stage
                if vals['complaint_stage_id'] == last_stage.id:
                    vals['complete_date'] = fields.Date.context_today(self)

        return super(CustomerComplaint, self).write(vals)

    def action_create_sale_return(self):
        self.ensure_one()

        if not self.sale_order_id:
            raise ValidationError(
                _("Please select a Sale Order before creating a Sale Return.")
            )

        if not self.picking_ids:
            raise ValidationError(
                _("Please select at least one Delivery Order before creating a Sale Return.")
            )

        sale_return = self.env['stock.sale.return'].create({
            'complaint_id': self.id,
            'so_id': self.sale_order_id.id,
            'picking_ids': [(6, 0, self.picking_ids.ids)],
            'remark': self.remark,
        })
        self.hide_sale_return = True

        return {
            'type': 'ir.actions.act_window',
            'name': _('Sale Return'),
            'res_model': 'stock.sale.return',
            'view_mode': 'form',
            'res_id': sale_return.id,
            'target': 'current',
        }

class CustomerComplaintLine(models.Model):
    _name = "customer.complaint.line"
    _description = "Customer Complaint Line"

    product_id = fields.Many2one("product.product", string="Product Name")
    product_code = fields.Char(string="Product Code", store=True)
    product_grade = fields.Many2one(
        "product.grade", string="Grade", related="product_id.product_grade"
    )
    coating_id = fields.Many2one(
        "product.coating", string="Coating", related="product_id.coating_id"
    )
    brand_id = fields.Many2one(
        "product.brand", string="Brand", related="product_id.brand_id"
    )
    model_id = fields.Many2one(
        "product.model", string="Model", related="product_id.model_id"
    )
    product_description = fields.Char("Description")
    specification = fields.Char(
        string="Detail Specification",
        related="product_id.product_tmpl_id.specification",
    )
    ft_ton = fields.Float(string="Ft/Ton")
    product_uom_id = fields.Many2one(
        "uom.uom",
        string="Unit",
        domain="[('category_id', '=', product_uom_category_id)]",
    )
    product_uom_category_id = fields.Many2one(related="product_id.uom_id.category_id")
    color_id = fields.Many2one(related="product_id.product_tmpl_id.product_color")
    qty = fields.Float(string="Delivered Qty",digits='Product Unit of Measure')
    amount = fields.Float(string="Amount", compute="_compute_amount", store=True)
    complaint_id = fields.Many2one(
        "customer.complaint",
        index=True,
        required=True,
        ondelete="cascade",
    )
    picking_id = fields.Many2one('stock.picking', string='Delivery Picking')
    ref_stock_move_id = fields.Many2one('stock.move', string="Ref Move")
    lot_id = fields.Many2one('stock.lot', readonly=True)
    product_uom = fields.Many2one('uom.uom', string="Doc     UOM")
    quantity = fields.Float(string="DOC Qty",digits='Product Unit of Measure')
    # base_uom_name = fields.Char('Base UOM', store=True)
    # base_qty = fields.Float('Base Qty', digits='Product Unit of Measure', default=1,
    #                         store=True)
    ground_qty = fields.Char('Inventory Qty')
    unit_price = fields.Float(string="Unit Price")
    effective_date = fields.Date("Effective Date")
    remark = fields.Char(string="Remark")
    balance = fields.Float(
        'Balance (Base)',
        compute='_compute_balance',
        digits='Product Unit of Measure',
    )

    @api.constrains(
        'quantity', 'base_qty', 'picking_id', 'product_id',
        'ref_stock_move_id', 'lot_id',
    )
    def check_availability(self):
        StockMove = self.env['stock.move']

        for rec in self:
            if not rec.picking_id or not rec.product_id:
                continue

            move = rec.ref_stock_move_id
            if not move:
                move = StockMove.search([
                    ('picking_id', '=', rec.picking_id.id),
                    ('product_id', '=', rec.product_id.id),
                    ('state', '=', 'done'),
                    ('origin_returned_move_id', '=', False),
                ], order='id', limit=1)

            if not move:
                raise ValidationError(_("Original Delivery Order stock move not found."))

            domain = [
                ('ref_stock_move_id', '=', move.id),
                ('id', '!=', rec.id),
            ]
            if rec.lot_id:
                domain.append(('lot_id', '=', rec.lot_id.id))

            claimed_base_qty = sum(
                self.search(domain).mapped('base_qty')
            )
            available_base_qty = rec.balance - claimed_base_qty

            if float_compare(
                    rec.base_qty,
                    available_base_qty,
                    precision_rounding=rec.product_id.uom_id.rounding,
            ) > 0:
                raise ValidationError(_(
                    "Insufficient Qty!\n"
                    "Available Qty: %(available)s\n"
                    "Requested Qty: %(requested)s"
                ) % {
                                          'available': available_base_qty,
                                          'requested': rec.base_qty,
                                      })

    @api.depends('picking_id', 'product_id', 'ref_stock_move_id')
    def _compute_balance(self):
        StockMove = self.env['stock.move']

        for rec in self:
            move = rec.ref_stock_move_id
            qty = 0.0

            # Find the original delivery move if the reference is missing.
            if not move and rec.picking_id and rec.product_id:
                move = StockMove.search([
                    ('picking_id', '=', rec.picking_id.id),
                    ('product_id', '=', rec.product_id.id),
                    ('state', '=', 'done'),
                    ('origin_returned_move_id', '=', False),
                ], order='id', limit=1)

            if not move:
                rec.balance = 0.0
                continue

            to_compute = move

            def get_rel_ids(current_move):
                nonlocal to_compute

                if not isinstance(current_move.id, int):
                    return

                returned_moves = StockMove.search([
                    ('origin_returned_move_id', '=', current_move.id),
                    ('state', '!=', 'cancel'),
                ])

                to_compute |= returned_moves

                for returned_move in returned_moves:
                    get_rel_ids(returned_move)

            get_rel_ids(move)

            for stock_move in to_compute:
                if stock_move.location_id == move.location_id:
                    qty += stock_move.base_qty
                else:
                    qty -= stock_move.base_qty

            rec.balance = max(qty, 0.0)



    @api.depends("qty", "unit_price")
    def _compute_amount(self):
        """Compute the total amount for each line based on quantity and unit price."""
        for line in self:
            line.amount = line.qty * line.unit_price

    @api.depends("product_id")
    def _compute_product_uom_id(self):
        for line in self:
            line.product_uom_id = line.product_id.uom_ids
