# Copyright 2013 Camptocamp SA - Guewen Baconnier
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).
from odoo import api, fields, models
from odoo.exceptions import UserError
from odoo.tools import float_compare
from odoo.tools.translate import _
from odoo.exceptions import ValidationError


class StockReserve(models.Model):
    _name = 'stock.reserve'
    _inherit = ["mail.thread"]
    _description = "Stock Reserve"

    desc = fields.Text('Description')
    name = fields.Char('Seq No.')
    date = fields.Date('Date', default=fields.Datetime.now)
    lines = fields.One2many('stock.reservation', 'reserve_id', string="Lines")
    company_id = fields.Many2one('res.company', string='Company', default=lambda self: self.env.company, readonly=True, store=True)
    location_id = fields.Many2one('stock.location', string="Source Location", domain="[('usage', '=', 'internal')]", required=True, default=lambda self: self.env.user.property_warehouse_id.lot_stock_id)
    state = fields.Selection(
        [
            ("draft", "Draft"),
            ("submit", "Submit"),
            ("cancel", "Cancel"),
            ("reject", "Rejected"),
            ("approved", "Final Approved"),
        ],
        string="Status",
        default="draft",
        copy=False,
        index=True,
        readonly=True,
        store=True,
        tracking=True,
    )
    reserve_state = fields.Char(string='Reserve State', compute="_compute_reserve_state", store=True)
    employee_id = fields.Many2one(
        "hr.employee",
        string="Request Person",
        tracking=True,
        required=True,
        copy=False,
        default=lambda self: self.env.user.employee_id,
    )
    department_id = fields.Many2one(
        "hr.department", string="Department", related="employee_id.department_id"
    )
    ref = fields.Char('Ref No.')

    def action_view_moves(self):
        self.ensure_one()
        ids = [ i.move_id.id for i in self.lines]
        domain = [("id", "in", ids)]
        action = {
            "name": _("Moves"),
            "type": "ir.actions.act_window",
            "res_model": "stock.move",
            "view_type": "list",
            "view_mode": "list,form",
            "domain": domain,
        }
        return action

    @api.model_create_multi
    def create(self, vals_list):
        """
        Multi-record safe create method with automatic sequence assignment.
        """
        for vals in vals_list:
            if not vals.get('name'):
                vals['name'] = self.env['ir.sequence'].next_by_code('stock.reserve') or _('New')
        return super(StockReserve, self).create(vals_list)

    @api.constrains('lines')
    def constrains_lines(self):
        for rec in self:
            if not rec.lines:
                raise ValidationError('Empty Lines')

    @api.depends('lines', 'lines.state')
    def _compute_reserve_state(self):
        for rec in self:
            state = 'draft'
            if rec.lines:
                line = rec.lines[0]
                state = line.state
            rec.reserve_state = state

    def action_reserve(self):
        for rec in self:
            for line in rec.lines:
                if line.state != 'draft':
                    raise ValidationError('Invalid State to Reserve')
                line.reserve()

    def action_release_reserve(self):
        for rec in self:
            for line in rec.lines:
                if line.state not in ['assigned', 'confirmed', 'partially_available', 'done']:
                    raise ValidationError('Invalid State to Release')
                line.release_reserve()

    def action_submit(self):
        self.write({"state": "submit"})

    def action_approve(self):
        self.write({"state": "approved"})


class StockReservation(models.Model):
    """Allow to reserve products.

    The fields mandatory for the creation of a reservation are:

    * product_id
    * product_uom_qty
    * product_uom
    * name

    The following fields are required but have default values that you may
    want to override:

    * company_id
    * location_id
    * location_dest_id

    Optionally, you may be interested to define:

    * date_validity  (once passed, the reservation will be released)
    * note
    """

    _name = "stock.reservation"
    _description = "Stock Reservation"
    _inherits = {"stock.move": "move_id"}

    note = fields.Text(string="Notes")
    move_id = fields.Many2one(
        "stock.move",
        "Reservation Move",
        required=True,
        readonly=True,
        ondelete="cascade",
        index=True,
    )
    date_validity = fields.Date("Validity Date")
    reserve_id = fields.Many2one('stock.reserve', string="Reserve")
    reserve_lot_id = fields.Many2one('stock.lot', string="Lot", )
    show_reserve_lot = fields.Boolean(string="Show Lot", compute='_compute_show_reserve_lot')
    product_code = fields.Char(
        string="Product Code",
        related='product_id.default_code',
        store=True
    )
    sale_uom_id = fields.Many2one('uom.uom', string="Sale UOM", related='product_id.sale_uom_id')
    sale_qty = fields.Float('Sale Qty', required=True, digits='Product Unit of Measure', default=1)
    base_uom_id = fields.Many2one('uom.uom', string='Base UOM', related='product_id.uom_id')

    @api.onchange('sale_qty')
    def _onchange_sale_qty(self):
        for rec in self:
            target_uom = rec.product_uom or rec.base_uom_id
            if rec.sale_uom_id and target_uom:
                rec.product_uom_qty = rec.sale_uom_id._compute_quantity(
                    rec.sale_qty,
                    target_uom,
                    rounding_method='HALF-UP',
                )

    def check_reserve_qty_available(self):
        quant_id = None
        if self.product_id.tracking == 'lot':
            if self.reserve_lot_id:
                quant_id = self.reserve_lot_id.quant_ids.filtered(lambda x: x.location_id == self.location_id and x.available_quantity >= self.product_qty)
                if not quant_id:
                    raise ValidationError("Not Available Stock to Reserve")
            else:
                raise ValidationError('Need Lot No.')
        else:
            quant_id = self.env['stock.quant'].search([
                ('product_id', '=', self.product_id.id),
                ('location_id', '=', self.location_id.id),
                ('available_quantity', '>=', self.product_qty),
            ], limit=1)
            if not quant_id:
                raise ValidationError("Not Available Stock to Reserve")
        self.tc_qty = self.product_qty
        return quant_id

    @api.onchange('product_id')
    def _compute_show_reserve_lot(self):
        for rec in self:
            rec.show_reserve_lot = rec.product_id.tracking == 'lot'

    @api.model
    def default_get(self, fields_list):
        """Fix default values

        - Ensure default value of computed field `product_qty` is not set
          as it would raise an error
        - Compute default `location_id` based on default `picking_type_id`.
          Note: `default_picking_type_id` may be present in context,
          so code that looks for default `location_id` is implemented here,
          because it relies on already calculated default
          `picking_type_id`.
        """
        # if there is 'location_id' field requested, ensure that
        # picking_type_id is also requested, because it is required
        # to compute location_id
        if "location_id" in fields_list and "picking_type_id" not in fields_list:
            fields_list = fields_list + ["picking_type_id"]

        res = super().default_get(fields_list)

        if "product_qty" in res:
            del res["product_qty"]

        # At this point picking_type_id and location_id
        # should be computed in default way:
        #     1. look up context
        #     2. look up ir_values
        #     3. look up property fields
        #     4. look up field.default
        #     5. delegate to parent model
        #reserve_id
        # If picking_type_id is present and location_id is not, try to find
        # default value for location_id
        if not res.get("picking_type_id", None):
            res["picking_type_id"] = self._default_picking_type_id()

        picking_type_id = res.get("picking_type_id")
        if picking_type_id and not res.get("location_id", False):
            picking = self.env["stock.picking"].new(
                {"picking_type_id": picking_type_id}
            )
            picking._onchange_picking_type()
            res["location_id"] = picking.location_id.id
        if "location_dest_id" in fields_list:
            res["location_dest_id"] = self._default_location_dest_id()
        if "product_uom_qty" in fields_list:
            res["product_uom_qty"] = 1.0
        return res

    @api.model
    def get_location_from_ref(self, ref):
        """Get a location from a xmlid if allowed
        :param ref: tuple (module, xmlid)
        """
        try:
            location = self.env.ref(ref, raise_if_not_found=True)
            location.check_access_rule("read")
            location_id = location.id
        except (UserError, ValueError):
            location_id = False
        return location_id

    @api.model
    def _default_picking_type_id(self):
        ref = "stock.picking_type_out"
        return self.env.ref(ref, raise_if_not_found=False).id

    @api.model
    def _default_location_dest_id(self):
        ref = "stock_reserve.stock_location_reservation"
        return self.get_location_from_ref(ref)

    def reserve(self):
        """Confirm reservations

        The reservation is done using the default UOM of the product.
        A date until which the product is reserved can be specified.
        """
        self.write({"date": fields.Datetime.now()})
        quant_id = self.check_reserve_qty_available()
        # Don't call _action_confirm() method to prevent assign picking
        # self.mapped("move_id").write({"state": "confirmed"})
        self.mapped("move_id")._action_confirm()
        line_ids = self.mapped("move_id").move_line_ids
        if len(line_ids) and self.product_id.tracking == 'lot' or self.reserve_lot_id:
            if quant_id:
                line_ids[0].write({
                    'quant_id': quant_id[0].id,
                    'lot_id': self.reserve_lot_id.id,
                })
            else:
                raise ValidationError('Nothing Found Lot Quant.')
        self.mapped("move_id")._action_assign()
        # print ('make er', sdlfj)
        return True

    def release_reserve(self):
        """
        Release moves from reservation
        """
        moves = self.mapped("move_id")
        moves._action_cancel()
        return True

    def _get_state_domain_release_reserve(self, mode):
        if mode == "reserve":
            return
        elif mode == "release":
            return "cancel"

    @api.model
    def release_validity_exceeded(self, ids=None):
        """Release all the reservation having an exceeded validity date"""
        domain = [
            ("date_validity", "<", fields.date.today()),
            ("state", "!=", "cancel"),
        ]
        if ids:
            domain.append(("id", "in", ids))
        self.env["stock.reservation"].search(domain).release_reserve()
        return True

    def unlink(self):
        """Release the reservation before the unlink"""
        self.release_reserve()
        return super().unlink()

    @api.onchange("product_id")
    def _onchange_product_id(self):
        """set product_uom and name from product onchange"""
        # save value before reading of self.move_id as this last one erase
        # product_id value
        self.move_id.product_id = self.product_id
        self.move_id._onchange_product_id()
        self.name = self.move_id.name
        self.product_uom = self.move_id.product_uom
        self._onchange_sale_qty()

    @api.onchange("product_uom_qty")
    def _onchange_quantity(self):
        """On change of product quantity avoid negative quantities"""
        if not self.product_id or self.product_uom_qty <= 0.0:
            self.product_uom_qty = 0.0

    def open_move(self):
        self.ensure_one()
        action_dict = self.env["ir.actions.act_window"]._for_xml_id(
            "stock.stock_move_action"
        )
        action_dict["name"] = _("Reservation Move")
        # open directly in the form view
        view_id = self.env.ref("stock.view_move_form").id
        action_dict.update(
            views=[(view_id, "form")],
            res_id=self.move_id.id,
        )
        return action_dict

    def write(self, vals):
        res = super().write(vals)
        rounding = self.product_uom.rounding
        if (
            "product_uom_qty" in vals
            and self.state in ["confirmed", "waiting", "partially_available"]
            and float_compare(
                self.product_id.virtual_available, 0, precision_rounding=rounding
            )
            >= 0
        ):
            self.reserve()
        return res

    def _get_reservations_to_assign_domain(self):
        return [
            ("state", "in", ["confirmed", "waiting", "partially_available"]),
            "|",
            ("date_validity", ">=", fields.date.today()),
            ("date_validity", "=", False),
        ]

    @api.model
    def assign_waiting_confirmed_reserve_moves(self):
        reservations_to_assign = self.search(self._get_reservations_to_assign_domain())
        for reservation in reservations_to_assign:
            reservation.reserve()
        return True
