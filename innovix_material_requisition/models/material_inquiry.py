from odoo import models, fields, api, _, Command
from odoo.exceptions import UserError, AccessError
from datetime import date, datetime,timedelta
from odoo.addons.dynamic_sequence_by_model.dynamic_sequence_by_model import get_dynamic_sequence
from collections import defaultdict
from odoo.tools.float_utils import float_repr


"""
    Model: Material Inquiry
    Description: Represents a material inquiry that contains new product from material requisition
    and terms and conditions."""


class MaterialInquiry(models.Model):
    _name = "material.inquiry"
    _inherit = ["mail.thread" ,"report.helper.mixin", "mail.activity.mixin"]
    _description = "Material Inquiry"

    name = fields.Char(tracking=True, copy=False, readonly=True)
    date = fields.Date(string="Date", required=True)
    line_ids = fields.One2many(
        "material.inquiry.line", "inquiry_id", string="Inquiry Lines", copy=True
    )
    state = fields.Selection(
        selection=[
            ("draft", "Draft"),
            ("submit", "Submit"),
            ("reject", "Rejected"),
            ("confirmed", "Confirmed"),
            ("done", "Closed"),
            ("cancel", "Cancelled"),
        ],
        string="Status",
        tracking=True,
        required=True,
        copy=False,
        default="draft",
    )
    description = fields.Html()
    active = fields.Boolean("Active", default=True)
    company_id = fields.Many2one(
        "res.company",
        string="Company",
        index=True,
        default=lambda self: self.env.company,
    )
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
    user_id = fields.Many2one(
        "res.users", string="Login User", default=lambda self: self.env.user
    )
    shipment_date = fields.Date(string="Shipment Date")
    mill = fields.Char(string="Mill")
    country_id = fields.Many2one(comodel_name="res.country", string="Country Origin")
    location_id = fields.Char(string="Port of Loading")
    standard = fields.Char(string="Standard")
    order_type_id = fields.Many2one("order.type", string="Order Type")
    type = fields.Selection([
        ('internal',"Local"),
        ('external',"Oversea")
    ])
    total_qty_by_uom = fields.Text(
        string="Doc Qty (total)",
        compute="_compute_total_qty_by_uom",
        readonly=True,
        store=False,
    )
    total_qty_by_base = fields.Text(
        string="Base Qty (total)",
        compute="_compute_total_qty_by_base",
        readonly=True,
        store=False,
    )
    total_purchased_qty = fields.Float(
        string="Total Purchased Qty",
        compute="_compute_purchased_qty",
        store=True
    )
    total_balance_qty = fields.Float(
        string="Total Balance Qty",
        compute="_compute_total_balance_qty",
        store=True
    )

    @api.depends("line_ids.balance_qty")
    def _compute_total_balance_qty(self):
        for rec in self:
            total = sum(rec.line_ids.mapped("balance_qty"))
            rec.total_balance_qty = total

    @api.depends("line_ids.purchased_qty")
    def _compute_purchased_qty(self):
        for rec in self:
            total = sum(rec.line_ids.mapped("purchased_qty"))
            rec.total_purchased_qty = total

    @api.depends("line_ids.qty", "line_ids.product_uom_id")
    def _compute_total_qty_by_uom(self):
        """
        Compute total quantities grouped by UOM across all inquiry lines.
        """
        for inquiry in self:
            totals = defaultdict(float)
            for line in inquiry.line_ids:
                if line.product_uom_id:
                    totals[line.product_uom_id.display_name] += line.qty
            # Prepare a nice string to display
            precision = self.env['decimal.precision'].precision_get(
                'Product Unit of Measure'
            )
            inquiry.total_qty_by_uom = ", ".join(
                [
                    f"{float_repr(qty, precision)} {uom}"
                    for uom, qty in totals.items()
                ]
            )

    @api.depends("line_ids")
    def _compute_total_qty_by_base(self):
        for inquiry in self:
            totals = defaultdict(float)
            for line in inquiry.line_ids:
                if line.base_uom_name:
                    totals[line.base_uom_name] += line.base_qty
            precision = self.env['decimal.precision'].precision_get(
                'Product Unit of Measure'
            )
            inquiry.total_qty_by_base = ", ".join(
                [
                    f"{float_repr(base_qty, precision)} {base_uom}"
                    for base_uom, base_qty in totals.items()
                ]
            )

    def unlink(self):
        raise AccessError("You are not allowed to delete records of this model.")

    def action_cancel(self):
        self.state = "cancel"

    def action_manual_close_wizard(self):
        res = self.env["dialog.box.wizard"].open_dialog(
            message="Are You Sure to Close?",
            action='self.env["material.inquiry"].browse(%(val)s).with_context({"rollback": True}).action_done()'
            % {"val": self.id},
            title="Confirm request:",
            mode="cancel_confirm",
            confirm_text=True,
        )
        return res

    def action_cancel_wizard(self):
        # Confirmation Msg
        res = self.env["dialog.box.wizard"].open_dialog(
            message="Are You Sure to Cancel?",
            action='self.env["material.inquiry"].browse(%(val)s).with_context({"rollback": True}).action_cancel()'
            % {"val": self.id},
            title="Confirm request:",
            mode="cancel_confirm",
            confirm_text=True,
        )
        return res

    def action_submit(self):
        self.write({"state": "submit"})

    def action_confirm(self):
        self.ensure_one()
        if not self.line_ids:
            raise UserError(
                _(
                    "You cannot confirm inquiry '%(inquiry)s' because it does not contain any product lines.",
                    inquiry=self.name,
                )
            )
        for inquiry_line in self.line_ids:
            if inquiry_line.qty <= 0.0:
                raise UserError(
                    _("You cannot confirm a inquiry with lines missing a quantity.")
                )
        self.state = "confirmed"

    def action_draft(self):
        self.ensure_one()
        self.state = "draft"

    def action_done(self):
        self.write({"state": "done"})

    @api.ondelete(at_uninstall=False)
    def _unlink_if_draft_or_cancel(self):
        if any(inquiry.state not in ("draft", "cancel") for inquiry in self):
            raise UserError(_("You can only delete draft or cancelled inquiries."))

    @api.model_create_multi
    def create(self, vals_list):
        """
        Override create to assign dynamic sequence to 'name'.
        Supports creating multiple records at once.
        """
        for vals in vals_list:
            vals['name'] = get_dynamic_sequence(self, 'MI', '') or _('New')
        records = super(MaterialInquiry, self).create(vals_list)
        return records

    # for report_py3o
    def get_print_time(self):
        utc_now = datetime.utcnow()
        real_time = utc_now + timedelta(hours=6, minutes=30)
        return real_time.strftime("%H:%M:%S")

    def total_qty(self):
        for inquiry in self:
            totals = 0.0
            for line in inquiry.line_ids:
                if line.qty:
                    totals += line.qty
            return totals


class MaterialInquiryLine(models.Model):
    _name = "material.inquiry.line"
    _description = "Material Inquiry Line"

    product_id = fields.Many2one("product.product", string="Stock Name")
    product_code = fields.Char(string="Stock Code", store=True)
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
    qty = fields.Float(string="Qty", digits='Product Unit of Measure')
    unit_price = fields.Float(string="Unit Price")
    amount = fields.Float(string="Amount", compute="_compute_amount", store=True)
    inquiry_id = fields.Many2one(
        "material.inquiry",
        string="Material Inquiry ID",
        index=True,
        required=True,
        ondelete="cascade",
    )
    pr_qty = fields.Float(string="PR Qty", digits='Product Unit of Measure')
    purchased_qty = fields.Float(string="Purchased Qty", digits='Product Unit of Measure')
    balance_qty = fields.Float(string="Balance Qty", digits='Product Unit of Measure')
    remark = fields.Char("Remark")
    categ_id = fields.Many2one(
        "product.category",
        string="Category",
        related="product_id.product_tmpl_id.categ_id",
        store=True,
        readonly=True,
    )
    toggle_product_flag = fields.Selection([('code','Code'),('description','Description'),('all','All')], string="Toggle Product Flag",
                                           compute="_compute_toggle_product_flag",)

    @api.depends("product_code", "product_description")
    def _compute_toggle_product_flag(self):
        for rec in self:
            if not rec.product_description and not rec.product_code:
                rec.toggle_product_flag = 'all'
            elif not rec.product_description and rec.product_code:
                rec.toggle_product_flag = 'code'
            elif rec.product_description and not rec.product_code:
                rec.toggle_product_flag = 'description'
            else:
                rec.toggle_product_flag = 'all'

    @api.onchange('product_code')
    def _onchange_product_code(self):
        for rec in self:
            if rec.product_code:
                rec.product_description = None

    @api.onchange('product_description')
    def _onchange_product_description(self):
        for rec in self:
            if rec.product_description:
                rec.product_code = None



    @api.depends("qty", "unit_price")
    def _compute_amount(self):
        """Compute the total amount for each line based on quantity and unit price."""
        for line in self:
            line.amount = line.qty * line.unit_price

    @api.depends("product_id")
    def _compute_product_uom_id(self):
        for line in self:
            line.product_uom_id = line.product_id.uom_ids

    @api.model_create_multi
    def create(self, vals_list):
        """
        Override create to automatically set 'product_code' from 'product_id'
        and support creating multiple records at once.
        """
        for vals in vals_list:
            if not vals.get("product_code") and vals.get("product_id"):
                product = self.env["product.product"].browse(vals["product_id"])
                vals["product_code"] = product.default_code
        return super(MaterialInquiryLine, self).create(vals_list)

    @api.onchange("product_code", "product_id")
    def onchange_product(self):
        if self.product_code:
            self.product_id = (
                self.env["product.product"]
                .search([("default_code", "=", self.product_code)], limit=1)
                .id
            )
        self.product_uom_id = self.product_id.uom_id.id

    @api.onchange("product_id")
    def onchange_product_id(self):
        if self.product_id:
            if not self.product_code:
                self.product_code = self.product_id.default_code
