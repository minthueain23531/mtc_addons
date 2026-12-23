from odoo import models, fields, api, _, Command
from odoo.exceptions import ValidationError, UserError, AccessError
from datetime import date, datetime,timedelta
from odoo.addons.dynamic_sequence_by_model.dynamic_sequence_by_model import (
    get_dynamic_sequence,
)

"""
    Model: Sale Demand
    Description: Represents a sale demand that contains product data and terms and conditions."""


class SaleDemand(models.Model):
    _name = "sale.demand"
    _inherit = ["mail.thread",'report.helper.mixin']
    _description = "Sale Demand"

    name = fields.Char(
        string="Demand",
        tracking=True,
        copy=False,
        readonly=True,
        default=lambda self: _("New"),
    )
    date = fields.Date(string="Date", required=True)
    expected_date = fields.Date(string='Expected Date')
    line_ids = fields.One2many(
        "sale.demand.line", "demand_id", string="Demand Lines", copy=True
    )
    state = fields.Selection(
        selection=[
            ("draft", "Draft"),
            ("confirmed", "Confirmed"),
            ("manual_close", "Closed"),
            ("cancel", "Cancelled"),
        ],
        string="Status",
        tracking=True,
        required=True,
        copy=False,
        default="draft",
    )
    active = fields.Boolean("Active", default=True)
    company_id = fields.Many2one(
        "res.company",
        string="Company",
        index=True,
        default=lambda self: self.env.company,
    )
    employee_id = fields.Many2one('hr.employee', default=lambda self: self.env.user.employee_id,string="Employee")
    department_id = fields.Many2one('hr.department', string="Department", related='employee_id.department_id')
    description = fields.Html()
    user_id = fields.Many2one(
        "res.users", string="Login User", default=lambda self: self.env.user
    )
    reason = fields.Char("Reason")

    @api.model_create_multi
    def create(self, vals_list):
        """Assign dynamic sequence for each sale demand"""
        for vals in vals_list:
            vals["name"] = get_dynamic_sequence(self, "SD", '') or _("New")
        return super(SaleDemand, self).create(vals_list)

    def unlink(self):
        raise AccessError("You are not allowed to delete records of this model.")

    def action_cancel(self):
        name = self.env.context.get("name")
        if name:
            self.reason = name
        self.write({"state": "cancel"})

    def action_manual_close_wizard(self):
        # Confirmation Msg
        res = self.env["dialog.box.wizard"].open_dialog(
            message="Are You Sure to Close?",
            action='self.env["sale.demand"].browse(%(val)s).with_context({"rollback": True,"name": "%(name)s"}).action_manual_close()'
                   % {"val": self.id, "name": self.name},
            title="Confirm request:",
            mode="cancel_confirm",
            confirm_text=True,
        )
        return res

    def action_cancel_wizard(self):
        # Confirmation Msg
        res = self.env["dialog.box.wizard"].open_dialog(
            message="Are You Sure to Cancel?",
            action='self.env["sale.demand"].browse(%(val)s).with_context({"rollback": True,"name": "%(name)s"}).action_cancel()'
                   % {"val": self.id, "name": self.name},
            title="Confirm request:",
            mode="cancel_confirm",
            confirm_text=True,
        )
        return res

    def action_confirm(self):
        self.ensure_one()
        if not self.line_ids:
            raise UserError(
                _(
                    "You cannot confirm sale demand '%(demand)s' because it does not contain any product lines.",
                    demand=self.name,
                )
            )
        for demand_line in self.line_ids:
            if demand_line.qty <= 0.0:
                raise UserError(
                    _("You cannot confirm a demand with lines missing a quantity.")
                )
        stock_users = self.env.ref('stock.group_stock_user').users
        if stock_users:
            msg = 'Sale Demand Form is created. pls kindly check'
            self.env['res.users']._notify_channel('info', msg, 'Sale Demand NOTIFICATION', False, stock_users.partner_id, action=None, params=None, model='sale.demand', res_id=self.id)
        self.state = "confirmed"

    def action_draft(self):
        self.ensure_one()
        self.state = "draft"

    def action_manual_close(self):
        name = self.env.context.get("name")
        if name:
            self.reason = name
        self.write(
            {
                "state": "manual_close",
            }
        )

    @api.ondelete(at_uninstall=False)
    def _unlink_if_draft_or_cancel(self):
        if any(demand.state not in ("draft", "cancel") for demand in self):
            raise UserError(_("You can only delete draft or cancelled demand."))

    def _cron_update_close_demands(self):
        today = date.today()
        overdue_records = self.search([
            ('expected_date', '<', today),
            ('state', 'in', ['draft','confirmed']),
        ])
        for record in overdue_records:
            record.state = 'manual_close'

    def get_print_time(self):
        utc_now = datetime.utcnow()
        real_time = utc_now + timedelta(hours=6, minutes=30)
        return real_time.strftime("%H:%M:%S")


class SaleDemandLine(models.Model):
    _name = "sale.demand.line"
    _description = "Sale Demand Line"

    product_id = fields.Many2one("product.product", string="Stock Name")
    product_code = fields.Char(string="Stock Code", store=True,related="product_id.default_code")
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
    product_uom_id = fields.Many2one(
        "uom.uom",
        string="Unit",
        domain="[('category_id', '=', product_uom_category_id)]",
    )
    product_uom_category_id = fields.Many2one(related="product_id.uom_id.category_id")
    color_id = fields.Many2one(related="product_id.product_tmpl_id.product_color")
    qty = fields.Float(string="Qty", digits="Product Unit of Measure")
    unit_price = fields.Float(string="Unit Price")
    remark = fields.Char(string="Remark")
    amount = fields.Float(string="Amount", compute="_compute_amount", store=True)
    demand_id = fields.Many2one(
        "sale.demand",
        string="Sale Demand ID",
        index=True,
        required=True,
        ondelete="cascade",
    )

    @api.onchange("product_code", "product_id")
    def onchange_product(self):
        if self.product_code:
            self.product_id = (
                self.env["product.product"]
                .search([("default_code", "=", self.product_code)], limit=1)
                .id
            )
        self.product_uom_id = self.product_id.uom_id.id

    @api.depends("qty", "unit_price")
    def _compute_amount(self):
        """Compute the total amount for each line based on quantity and unit price."""
        for line in self:
            line.amount = line.qty * line.unit_price

    @api.depends("product_id")
    def _compute_product_uom_id(self):
        for line in self:
            line.product_uom_id = line.product_id.uom_ids
