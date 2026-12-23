    # -*- coding: utf-8 -*-

from odoo import api, fields, models, _
from odoo.exceptions import ValidationError, UserError, AccessError
from datetime import date, datetime, timedelta
from odoo.addons.dynamic_sequence_by_model.dynamic_sequence_by_model import (
    get_dynamic_sequence,
)
from collections import defaultdict

class MaterialRequisition(models.Model):
    _name = "material.requisition"
    _inherit = ["mail.thread","report.helper.mixin", "mail.activity.mixin"]
    _description = "Material Requisition"

    def _approver_1_ids_domain(self):
        return [("id", "in", self.env.company.approver_1_ids.ids)]

    def _approver_2_ids_domain(self):
        return [("id", "in", self.env.company.approver_2_ids.ids)]

    def _approver_3_ids_domain(self):
        return [("id", "in", self.env.company.approver_3_ids.ids)]

    name = fields.Char(string="Sr No.", tracking=True, copy=False)
    employee_id = fields.Many2one(
        "hr.employee",
        string="Request Person",
        tracking=True,
        required=True,
        copy=False,
        default=lambda self: self.env.user.employee_id,
    )
    schedule_date = fields.Datetime(
        string="Date", tracking=True, required=True, default=lambda self: datetime.now()
    )
    department_id = fields.Many2one(
        "hr.department", string="Department", related="employee_id.department_id"
    )
    note = fields.Text("Note.", tracking=True)
    warehouse_id = fields.Many2one("stock.warehouse", string="Warehouse")
    location_id = fields.Many2one(
        "stock.location",
        string="Source Warehouse",
        tracking=True,
        domain="[('usage', '=', 'internal')]",
        default=lambda self: self.env.user.property_warehouse_id.lot_stock_id,
    )
    location_dest_id = fields.Many2one(
        "stock.location",
        string="Destination Warehouse",
        tracking=True,
        required=True,
        # default= lambda self: self.env.user.property_warehouse_id.lot_stock_id,
    )
    # default=lambda self: self.env.user.property_warehouse_id.lot_stock_id,
    line_ids = fields.One2many(
        "material.requisition.items",
        "request_id",
        string="Request Line",
        tracking=True,
        copy=True,
    )
    approver_1_ids = fields.Many2many(
        "hr.employee",
        "rel_mr_approver_1",
        "employee_id",
        "approver_id",
        string="Approver I",
        domain=_approver_1_ids_domain,
        required=False,
        default=lambda self: self.env.company.approver_1_ids,
    )
    approver_2_ids = fields.Many2many(
        "hr.employee",
        "rel_mr_approver_2",
        "employee_id",
        "approver_id",
        string="Approver II",
        domain=_approver_2_ids_domain,
        required=False,
        default=lambda self: self.env.company.approver_2_ids,
    )
    approver_3_ids = fields.Many2many(
        "hr.employee",
        "rel_mr_approver_3",
        "employee_id",
        "approver_id",
        string="Approver III",
        domain=_approver_3_ids_domain,
        required=False,
        default=lambda self: self.env.company.approver_3_ids,
    )
    state = fields.Selection(
        [
            ("draft", "Draft"),
            ("submit", "Submit"),
            ("reviewed", "Reviewed"),
            ("hod_approve", "HOD Approved"),
            ("cancel", "Cancel"),
            ("reject", "Rejected"),
            ("approve_1", "Approve By Approver 1"),
            ("approve_2", "Approve By Approver 2"),
            ("approve_3", "Approve By Approver 3"),
            ("final_approve", "Final Approved"),
            ("manual_close", "Manual Closed"),
        ],
        string="Status",
        default="draft",
        copy=False,
        index=True,
        readonly=True,
        store=True,
        tracking=True,
    )
    picking_state = fields.Selection(
        [
            ("draft", "Draft"),
            ("partial", "Partial"),
            ("full", "Fully"),
        ],
        string="Transfer Status",
        compute="_compute_picking_state",
        store=True,
    )
    assign_date = fields.Date("Assign Date", copy=False)
    required_date = fields.Datetime(
        string="Required Date", tracking=True, required=True, default=lambda self: datetime.now()
    )
    picking_line = fields.One2many("stock.picking", "mr_id", string="Picking")
    register_to_pr = fields.Boolean("Register To PR", copy=False, tracking=True)
    generate_pr = fields.Boolean("Generate PR", copy=False, tracking=True)
    register_to_mo = fields.Boolean("Register To MO", copy=False)
    register_to_mr = fields.Boolean("Register To Maintenance Request", copy=False)
    company_id = fields.Many2one(
        "res.company",
        string="Company",
        index=True,
        default=lambda self: self.env.company,
    )
    has_request_to_cancel = fields.Boolean("Requested To Cancel.")
    is_request_user = fields.Boolean(
        "Is Request User", compute="compute_is_request_user"
    )
    request_type = fields.Selection(
        [
            ("stock_transfer", "Warehouse Transfer"),
            ("material_usage", "Material Usage"),
            ("sales_demand", "Sales Demand"),
            ("purchase_request", "Purchase Request"),
        ],
        string="Request Type",
        default="stock_transfer",
        required=True,
    )
    request_type_id = fields.Many2one('mr.request.type', string="Request Type", required=True)
    order_type = fields.Many2one(
        "order.type", string="Order Type", store=True, tracking=True
    )
    purchase_request_ids = fields.Many2many(
        "purchase.request",
        compute="_compute_purchase_requests",
        string="Purchase Requests",
    )
    purchase_request_id = fields.Many2one(
        "purchase.request",
        compute="_compute_purchase_requests",
        string="Purchase Request",
    )
    user_id = fields.Many2one(
        "res.users", string="Login User", default=lambda self: self.env.user
    )
    reason = fields.Char("Reason")
    # total_qty_by_uom = fields.Text(
    #     string="Doc Qty (total)",
    #     compute="_compute_total_qty_by_uom",
    #     readonly=True,
    #     store=False,
    # )
    # total_qty_by_base = fields.Text(
    #     string="Base Qty (total)",
    #     compute="_compute_total_qty_by_uom",
    #     readonly=True,
    #     store=False,
    # )
    total_doc_qty = fields.Float(
        string="Doc Qty (total)",
        compute="_compute_total_qty_by_uom",
        readonly=True,
        store=False,
    )
    total_base_qty = fields.Float(
        string="Base Qty (total)",
        compute="_compute_total_qty_by_uom",
        readonly=True,
        store=False,
    )

    hide_reset_to_draft_btn = fields.Boolean(compute="_compute_hide_btn")
    hide_register_to_pr_btn = fields.Boolean(
        string="Hide Register To PR",
        compute="_compute_request_type_buttons",
    )

    hide_wh_transfer_btn = fields.Boolean(
        string="Hide Warehouse Transfer",
        compute="_compute_request_type_buttons",
    )
    hide_review_btn = fields.Boolean(compute='compute_hide_review_btn')
    hide_hod_approve_btn = fields.Boolean(compute='compute_hide_hod_approve_btn')
    material_usage_line = fields.One2many('material.usage', 'mr_id', string="Usage Line")
    material_usage_count = fields.Integer(
        string="Material Usage Count",
        compute="_compute_material_usage_count",
    )
    backup_data_ref = fields.Char(string="Back Data Ref", tracking=True)
    has_sufficient_qty = fields.Boolean(
        compute="_compute_sufficient_qty",
        store=True
    )

    @api.depends(
        'line_ids.product_id',
        'line_ids.product_uom',
        'line_ids.product_uom_qty',
        'material_usage_line.material_lines.product_id',
        'material_usage_line.material_lines.uom_id',
        'material_usage_line.material_lines.usage_qty'
    )
    def _compute_sufficient_qty(self):
        for mr in self:
            sufficient = False

            for mr_line in mr.line_ids:
                total_used = 0.0

                for usage in mr.material_usage_line:
                    for usage_line in usage.material_lines:

                        if mr_line.product_id != usage_line.product_id:
                            continue

                        if usage_line.uom_id.category_id != mr_line.product_uom.category_id:
                            continue

                        used_qty = usage_line.uom_id._compute_quantity(
                            usage_line.usage_qty,
                            mr_line.product_uom
                        )

                        total_used += used_qty

                if mr_line.product_uom_qty - total_used > 0:
                    sufficient = True
                    break

            mr.has_sufficient_qty = sufficient

    def compute_hide_review_btn(self):
        for rec in self:
            rec.hide_review_btn = not rec.employee_id.coach_id == self.env.user.employee_id

    def compute_hide_hod_approve_btn(self):
        for rec in self:
            rec.hide_hod_approve_btn = not rec.employee_id.department_id.manager_id == self.env.user.employee_id

    def _compute_material_usage_count(self):
        for rec in self:
            rec.material_usage_count = self.env['material.usage'].search_count([
                ('mr_id', '=', rec.id)
            ])

    def action_view_material_usage(self):
        self.ensure_one()
        action = self.env.ref('innovix_material_usage.action_material_usage').read()[0]
        action['domain'] = [('mr_id', '=', self.id)]
        action['context'] = {
            'default_mr_id': self.id,
            'default_location_id': self.location_dest_id.id,
        }
        if self.material_usage_count == 1:
            action['view_mode'] = 'form'
            action['res_id'] = self.material_usage_line.id
        return action

    def action_reviewed(self):
        self.write({'state': 'reviewed'})

    def action_hod_approve(self):
        self.write({'state': 'hod_approve'})

    @api.depends(
        "state",
        "request_type_id",
        "request_type_id.is_purchase_request",
        "request_type_id.is_warehouse_transfer",
    )
    def _compute_request_type_buttons(self):
        for rec in self:
            rec.hide_register_to_pr_btn = True
            rec.hide_wh_transfer_btn = True

            if not rec.request_type_id:
                continue

            if rec.request_type_id.is_purchase_request:
                rec.hide_register_to_pr_btn = rec.state != "final_approve"
                rec.hide_wh_transfer_btn = True
            elif rec.request_type_id.is_warehouse_transfer:
                rec.hide_wh_transfer_btn = rec.state != "final_approve"
                rec.hide_register_to_pr_btn = True



    @api.depends('state', 'create_uid')
    def _compute_hide_btn(self):
        for rec in self:
            rec.hide_reset_to_draft_btn = not (
                    rec.state == 'submit' and rec.create_uid.id == self.env.uid
            )

    def _mi_ids_domain(self):
        # Collect MIs already linked to any MR
        used_mi_ids = self.env['material.requisition'].mapped('mi_ids').ids
        return [
            ('state', '=', 'confirmed'),
            ('id', 'not in', used_mi_ids)
        ]

    mi_ids = fields.Many2many('material.inquiry', string="MI ID", domain=_mi_ids_domain)
    sale_order_ids = fields.Many2many(
        'sale.order',
        string="Sales Orders",
        domain="[('state', '=', 'sale'), ('order_type', '=', order_type)]"
    )

    @api.constrains("mi_ids")
    def _check_unique_mi(self):
        for rec in self:
            for mi in rec.mi_ids:
                mrs = self.search([("id", "!=", rec.id), ("mi_ids", "in", mi.id)])
                if mrs:
                    raise ValidationError(
                        f"Material Inquiry {mi.name} is already linked to another Material Requisition."
                    )

    @api.constrains("order_type", "mi_ids")
    def _check_order_type_constraint(self):
        for rec in self:
            for mi in rec.mi_ids:
                if rec.order_type and mi.order_type_id and rec.order_type != mi.order_type_id:
                    raise ValidationError(
                        f"MR {mi.name} has a different Order Type ({mi.order_type_id.name}) than the selected Order Type ({rec.order_type.name})."
                    )

    @api.onchange("mi_ids")
    def _onchange_mi_ids(self):
        """
        This method computes `request_line_ids` based on the material inquiry items
        related to the selected MI IDs.
        """
        for request in self:
            self.line_ids = [(5, 0, 0)]
            lines = []
            for mi in request.mi_ids:
                for item in mi.line_ids:
                    lines.append(
                        (
                            0,
                            0,
                            {
                                "product_code": item.product_code,
                                "product_id": item.product_id.id,
                                "product_uom_qty": item.qty,
                                "product_uom": item.product_uom_id.id,
                                "mi_id": mi.id,
                            },
                        )
                    )
                    request.line_ids = [(5, 0, 0)] + lines

    @api.onchange("sale_order_ids")
    def _onchange_sale_order_ids(self):
        for request in self:
            request.line_ids = [(5, 0, 0)]  # clear existing lines
            lines = []

            for order in request.sale_order_ids:
                for line in order.order_line:
                    lines.append(
                        (
                            0,
                            0,
                            {
                                "product_code": line.product_id.product_tmpl_id.default_code,
                                "product_id": line.product_id.id,
                                "product_uom_qty": line.sale_qty,
                                "product_uom": line.sale_uom_id.id,
                                "done_uom_id": line.sale_uom_id.id,
                                "order_id": line.order_id.id,
                                "remark": line.remark,
                            },
                        )
                    )

            request.line_ids = [(5, 0, 0)] + lines

    @api.depends("line_ids.product_uom_qty")
    def _compute_total_qty_by_uom(self):
        for rec in self:
            rec.total_doc_qty = sum(rec.line_ids.mapped('product_uom_qty')) if rec.line_ids else 0.0
            rec.total_base_qty = sum(rec.line_ids.mapped('base_qty')) if rec.line_ids else 0.0
        # for inquiry in self:
        #     totals = defaultdict(float)
        #     for line in inquiry.line_ids:
        #         if line.product_uom:
        #             totals[line.product_uom.display_name] += line.product_uom_qty
        #     # Prepare a nice string to display
        #     inquiry.total_qty_by_uom = ", ".join(
        #         [f"{product_uom_qty} {uom}" for uom, product_uom_qty in totals.items()]
        #     )

    # @api.depends("line_ids")
    # def _compute_total_qty_by_base(self):
        # for inquiry in self:
        #     totals = defaultdict(float)
        #     for line in inquiry.line_ids:
        #         # only sum if attributes exist
        #         if hasattr(line, "base_qty") and hasattr(line, "base_uom_name"):
        #             if line.base_uom_name:
        #                 totals[line.base_uom_name] += line.base_qty
        #     inquiry.total_qty_by_base = ", ".join(
        #         [f"{base_qty} {base_uom}" for base_uom, base_qty in totals.items()]
        #     )

    def action_register_to_pr(self):
        for rec in self:
            rec.register_to_pr = True

    def unlink(self):
        raise AccessError("You are not allowed to delete records of this model.")

    @api.constrains("line_ids", "state")
    def check_line_exist(self):
        for rec in self:
            if not rec.line_ids:
                raise ValidationError("Empty Request Line.")

    @api.depends("purchase_request_ids")
    def _compute_purchase_requests(self):
        for record in self:
            # Get PRs linked to this MR
            prs = self.env["purchase.request"].search([("mr_ids", "in", record.id)])
            record.purchase_request_ids = prs
            record.purchase_request_id = prs[:1].id if prs else False

    def write(self, vals):
        res = super().write(vals)
        if "generate_pr" in vals and vals["generate_pr"]:
            self.action_generate_pr()
        return res

    def action_multiple_generate_pr(self):
        if not self:
            raise UserError(_("No MR selected to generate PR."))

        invalid = self.filtered(lambda r: r.state not in ["approve_3", "final_approve"])
        if invalid:
            raise UserError(
                _(
                    "The following Material Requisitions cannot generate PRs because their state is not 'approve_3':\n%s"
                )
                % "\n".join(f"{r.name} (State: {r.state})" for r in invalid)
            )

        # Check if all order_types are the same
        order_types = self.mapped("order_type")
        if len(order_types) != 1:
            raise UserError(
                _(
                    "All selected MRs must have the same Order Type to generate a single PR."
                )
            )

        order_type = order_types[0]

        # Check if there's already an existing PR with draft state for any of the MRs
        existing_pr = self.env["purchase.request"].search(
            [("mr_ids", "in", self.ids), ("state", "=", "draft")], limit=1
        )

        if not existing_pr:
            self.env["purchase.request"].create(
                {
                    "shipment_date": fields.Date.context_today(self),
                    "mr_ids": [(4, mr.id) for mr in self],
                    "currency_id": self[
                        0
                    ].company_id.currency_id.id,  # Assumes all MRs are from same company
                    "order_type": order_type.id,
                    "state": "draft",
                }
            )

        for requisition in self:
            requisition.generate_pr = True
            requisition.register_to_pr = True

    def action_generate_pr(self):
        for requisition in self:
            if requisition.generate_pr:
                existing_pr = self.env["purchase.request"].search(
                    [("mr_ids", "in", requisition.id), ("state", "=", "draft")]
                )
                if not existing_pr:
                    self.env["purchase.request"].create(
                        {
                            "shipment_date": fields.Date.context_today(self),
                            "mr_ids": [(4, requisition.id)],
                            "currency_id": requisition.company_id.currency_id.id,
                            "order_type": requisition.order_type.id,
                            "state": "draft",
                        }
                    )

    def compute_is_request_user(self):
        for rec in self:
            rec.is_request_user = (
                True if rec.env.user.employee_id == rec.employee_id else False
            )

    def action_cancel(self):
        name = self.env.context.get("name")
        if name:
            self.reason = name
        self.write({"state": "cancel"})

    def action_manual_close(self):
        if self.purchase_request_id and self.purchase_request_id.state != 'manual_close':
            raise UserError(_("This MR is used in a Purchase Request and cannot be closed."))
        name = self.env.context.get("name")
        if name:
            self.reason = name
        self.write(
            {
                "state": "manual_close",
                "register_to_pr": False,
            }
        )

    @api.depends("picking_line")
    def _compute_picking_state(self):
        for rec in self:
            state = "draft"
            if rec.state in ["approve_3", "final_approve"]:
                is_full = rec.line_ids.filtered(
                    lambda x: x.issued_qty >= x.product_uom_qty
                )
                if not is_full:
                    is_partial = rec.line_ids.filtered(
                        lambda x: x.issued_qty > 0.0
                                  and x.issued_qty < x.product_uom_qty
                    )
                    if is_partial:
                        state = "partial"
                else:
                    state = "full"
            rec.picking_state = state

    def action_view_internal_picking(self):
        self.ensure_one()
        domain = [("mr_id", "=", self.id)]
        action = {
            "name": _("Transfer"),
            "type": "ir.actions.act_window",
            "res_model": "stock.picking",
            "view_type": "list",
            "view_mode": "list,form",
            "domain": domain,
            "context": { 'search_default_internal': 1, 'restricted_picking_type_code': 'internal' },
        }
        return action

    def action_generate_internal_picking(self):
        # Reset done_qty to 0
        to_reset_lines = self.line_ids.filtered(lambda x: x.done_qty > 0.0)
        for reset in to_reset_lines:
            reset.done_qty = 0.0
        return {
            "type": "ir.actions.act_window",
            "name": _("Initialize Issue"),
            "res_model": "material.requisition",
            "view_mode": "form",
            "res_id": self.id,
            "target": "new",
            "views": [
                (
                    self.env.ref(
                        "innovix_material_requisition.view_material_requisition_wizard"
                    ).id,
                    "form",
                )
            ],
            "context": { 'search_default_internal': 1, 'restricted_picking_type_code': 'internal' },
        }

    def prepare_assign_transfer(self):
        return {
            "name": "/",
            "location_id": self.location_id.id,
            "location_dest_id": self.location_dest_id.id,
            "scheduled_date": self.assign_date,
            "origin": self.name,
            "mr_id": self.id,
            "request_type_id": self.request_type_id.id,
            "order_type_id": self.order_type.id,
            "res_branch_id": self.branch_id.id,
        }

    def prepare_stock_move(self, line):
        return {
            "name": line.product_id.name,
            "product_id": line.product_id.id,
            "product_uom": line.done_uom_id.id,
            "product_uom_qty": line.done_qty,
            "description_picking": line.remark,
            "mr_item_id": line.id,
            "remark": line.remark,
        }


    def action_assign_transfer(self):
        # We make a transfer that user selected qty & product line.
        # We link Internal Picking & MR with mr_id and mr_item_id.
        # mr_id is material.requisition primary key.
        # mr_item_id is material.requisition.items primary key.
        for rec in self:
            warehouse_id = self.env["stock.warehouse"].search(
                [("view_location_id", "=", rec.location_id.location_id.id)]
            )
            if not warehouse_id:
                raise ValidationError("Not Found Source Warehouse..")
            if not rec.location_dest_id:
                raise ValidationError("Not Found Destination Warehouse")
            if not self.line_ids.filtered(lambda x: x.done_qty > 0.0 and x.done_uom_id):
                raise ValidationError(
                    "Validation Fail. Please Check Quantity and Unit Of Measure.."
                )

            # Close For Dynamic Passing Data
            # vals = {
            #     "name": "/",
            #     "picking_type_id": warehouse_id.sudo().int_type_id.id,
            #     "location_id": rec.location_id.id,
            #     "location_dest_id": rec.location_dest_id.id,
            #     "scheduled_date": rec.assign_date,
            #     "origin": rec.name,
            #     "mr_id": rec.id,
            # }
            vals = self.prepare_assign_transfer()
            vals.update({"picking_type_id": warehouse_id.sudo().int_type_id.id, })
            picking_id = self.env["stock.picking"].create(vals)
            res = []
            line_ids = self.line_ids.filtered(
                lambda x: x.done_qty > 0.0 and x.done_uom_id
            )
            for line in line_ids:
                line_val = self.prepare_stock_move(line)
                line_val.update({
                    "picking_id": picking_id.id,
                    "location_id": rec.location_id.id,
                    "location_dest_id": rec.location_dest_id.id,
                })
                res.append(line_val)
            line_vals = [(0, 0, l) for l in res]
            if line_vals:
                picking_id.write({"move_ids_without_package": line_vals})

    def action_submit(self):
        self.write({"state": "submit"})

    def action_approve(self):
        self.write({"state": "final_approve"})

    def action_approve_1(self):
        if self.env.user.employee_id.id not in self.approver_1_ids.ids:
            raise ValidationError(
                "You are not allow to approve. Please contact to Administrator"
            )
        self.write({"state": "approve_1"})

    def action_approve_2(self):
        if self.env.user.employee_id.id not in self.approver_2_ids.ids:
            raise ValidationError(
                "You are not allow to approve. Please contact to Administrator"
            )
        self.write({"state": "approve_2"})

    def action_approve_3(self):
        if self.env.user.employee_id.id not in self.approver_3_ids.ids:
            raise ValidationError(
                "You are not allow to approve. Please contact to Administrator"
            )
        self.write({"state": "approve_3"})

    def action_reset_to_draft(self):
        self.write({"state": "draft"})

    def action_reject(self):
        self.write({"state": "reject"})

    def action_manual_close_wizard(self):
        # Confirmation Msg
        res = self.env["dialog.box.wizard"].open_dialog(
            message="Are You Sure to Close?",
            action='self.env["material.requisition"].browse(%(val)s).with_context({"rollback": True,"name": "%(name)s"}).action_manual_close()'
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
            action='self.env["material.requisition"].browse(%(val)s).with_context({"rollback": True,"name": "%(name)s"}).action_cancel()'
                   % {"val": self.id, "name": self.name},
            title="Confirm request:",
            mode="cancel_confirm",
            confirm_text=True,
        )
        return res

    def action_request_to_cancel(self):
        # Confirmation Msg
        res = self.env["dialog.box.wizard"].open_dialog(
            message="Please Reason?",
            action='self.env["material.requisition"].browse(%(val)s).with_context({"rollback": True}).set_to_request_cancel()'
                   % {"val": self.id},
            title="Confirm request:",
            mode="cancel_confirm",
            confirm_text=True,
        )
        return res

    def action_cancel_to_request(self):
        self.state = "cancel"
        self.has_request_to_cancel = False

    def set_to_request_cancel(self):
        reason = self._context.get("name")
        if not reason:
            raise ValidationError("Please Give me Reason.")
        to_partner_ids = None

        # get to sent approve ids
        if self.state == "approve_1":
            to_partner_ids = self.approver_1_ids
        elif self.state == "approve_2":
            to_partner_ids = self.approver_2_ids
        elif self.state == "approve_3":
            to_partner_ids = self.approver_3_ids

        if not to_partner_ids:
            raise ValidationError("Invalid Cancel Request Confirmation..")

        # Msg Notification
        self.env["mail.message"].create(
            {
                "subject": "Confirmation to Approve Cancel Request",
                "date": date.today(),
                "author_id": self.env.user.partner_id.id,
                "partner_ids": [(6, 0, to_partner_ids.ids)],
                "body": reason,
                "model": "material.requisition",
                "res_id": self.id,
            }
        )

        # Flag For Cancel Request
        self.has_request_to_cancel = True
        return True

    @api.model_create_multi
    def create(self, vals_list):
        """
        Batch-safe create for Material Requisition:
        - Validates order_type
        - Generates dynamic sequence MR number
        """
        for vals in vals_list:
            if not vals.get("order_type"):
                raise UserError("Order type must be specified")

            order_type = self.env["order.type"].browse(vals["order_type"])
            short_code = order_type.short_code if order_type.use_short_code else ""
            vals["name"] = get_dynamic_sequence(self, "MR", short_code) or _("New")

        return super(MaterialRequisition, self).create(vals_list)

    def write(self, vals):
        if "order_type" in vals:
            for record in self:
                if record.name:
                    raise UserError(
                        "You cannot change Order Type after the record is created."
                    )
        return super(MaterialRequisition, self).write(vals)

        # for report_py3o

    def get_print_time(self):
        utc_now = datetime.utcnow()
        real_time = utc_now + timedelta(hours=6, minutes=30)
        return real_time.strftime("%H:%M:%S")

    # for report py3o
    def get_reserves(self):
        reserve_list = self.stock_reserve_ids.mapped('name')
        return ", ".join(reserve_list) if reserve_list else ""

    # When the Order Type is changed, all selected products in the line items will be automatically cleared.
    @api.onchange("order_type")
    def _onchange_order_type(self):
        if not self.order_type:
            return
        current_type_name = self.order_type
        lines_to_remove = self.line_ids.filtered(
            lambda l: l.product_id
                      and l.product_id.categ_id.order_type
                      and l.product_id.categ_id.order_type != current_type_name
        )
        if lines_to_remove:
            self.line_ids -= lines_to_remove

class MaterialRequisitionItems(models.Model):
    _name = "material.requisition.items"
    _description = "Material Requisition Items"

    product_code = fields.Char(string="Material Code", store=True)
    product_id = fields.Many2one(
        "product.product",
        string="Material Name",
    )
    # domain="[('is_storable', '=', True), ('type', 'in', ['consu'])]"
    product_uom_qty = fields.Float(string="Quantity", digits='Product Unit of Measure', default=1)
    product_uom = fields.Many2one(
        "uom.uom",
        string="Unit of Measure",
        domain="[('category_id', '=', product_uom_category_id)]",
    )
    product_uom_category_id = fields.Many2one(related="product_id.uom_id.category_id")
    # grade_id = fields.Many2one('product.grade', string="Grade", related='product_id.product_grade')
    categ_id = fields.Many2one(
        "product.category", string="Category", related="product_id.categ_id"
    )
    class_id = fields.Many2one(
        "product.class", string="Class", related="product_id.class_id"
    )
    # group_id = fields.Many2one('product.group', string="Group", related='product_id.product_group')
    brand_id = fields.Many2one(
        "product.brand", string="Brand", related="product_id.brand_id"
    )
    html_color = fields.Char("Color")
    product_color = fields.Many2one('product.color', string='Color', related="product_id.product_color", store=True,
                                    readonly=True)
    request_id = fields.Many2one("material.requisition", string="Request")
    mi_id = fields.Many2one("material.inquiry", string="MI ID")
    order_id = fields.Many2one('sale.order', string="Sale Order")
    mil_name = fields.Char("Mil Name")
    country = fields.Char("Country of Origin")
    country_of_origin = fields.Many2one("res.country",string="Country Of Origin", related='product_id.country_of_origin')
    item_type = fields.Selection(
        related="product_id.type",
        string="Item Type",
        store=True,
        readonly=True
    )
    specification = fields.Char("Specification / Detail", related="product_id.specification", store=True, readonly=True)
    mr_generate_id = fields.Many2one(
        "material.requisition.items.generate", string="Generate"
    )
    done_qty = fields.Float("Done Quantity", digits='Product Unit of Measure', copy=False)
    done_uom_id = fields.Many2one(
        "uom.uom",
        string="Done Unit",
        domain="[('category_id', '=', product_uom_category_id)]",
    )
    remark = fields.Char("Remark")
    description = fields.Char("Description")
    issued_qty = fields.Float(
        "Usage quantity", compute="_compute_picking_qty", store=True
    )
    cancel_qty = fields.Float("Cancel Qty", compute="_compute_picking_qty", store=True)
    order_type = fields.Many2one(
        'order.type',
        string='Order Type',
        related='request_id.order_type',
        store=True,
        readonly=True,
    )
    remaining_qty = fields.Float(
        "Remaining Quantity", compute="_compute_picking_remaining_qty", store=True
    )
    on_hand_qty = fields.Float(string='On Hand Qty', store=True)
    base_uom = fields.Char('Base UOM', store=True)

    @api.constrains("product_uom_qty", "done_qty")
    def _check_positive_quantity(self):
        for record in self:
            if record.product_uom_qty < 0:
                raise ValidationError("Quantity cannot be negative.")

            done_in_initial = record.done_uom_id._compute_quantity(
                record.done_qty,
                record.product_uom, rounding_method='HALF-UP'
            )

            if done_in_initial > record.product_uom_qty:
                raise ValidationError(
                    "Done quantity cannot be greater than product quantity."
                )

            if done_in_initial > record.remaining_qty:
                raise ValidationError(
                    "Done quantity cannot be greater than Remaining quantity."
                )

    @api.depends("request_id.picking_line", "request_id.picking_line.state")
    def _compute_picking_qty(self):
        for rec in self:
            issued_line_ids = self.env["stock.move"].search(
                [
                    ("product_id", "=", rec.product_id.id),
                    ("mr_item_id", "=", rec.id),
                    ("state", "!=", "cancel"),
                ]
            )
            cancel_line_ids = self.env["stock.move"].search(
                [
                    ("product_id", "=", rec.product_id.id),
                    ("mr_item_id", "=", rec.id),
                    ("state", "=", "cancel"),
                ]
            )
            issue_qty = cancel_qty = 0.0
            # for line in issued_line_ids:
            #     issue_qty += rec.product_uom._compute_quantity(
            #         line.quantity if line.quantity > 0.0 else line.product_uom_qty,
            #         line.product_uom,
            #         rounding_method="HALF-UP",
            #     )
            # for line in cancel_line_ids:
            #     cancel_qty += rec.product_uom._compute_quantity(
            #         line.quantity if line.quantity > 0.0 else line.product_uom_qty,
            #         line.product_uom,
            #         rounding_method="HALF-UP",
            #     )
            # rec.issued_qty = issue_qty
            # rec.cancel_qty = cancel_qty
            for line in issued_line_ids:
                line_qty = line.quantity if line.quantity > 0.0 else line.product_uom_qty

                issue_qty += line.product_uom._compute_quantity(
                    line_qty,
                    rec.product_uom,
                    rounding_method="HALF-UP",
                )

            for line in cancel_line_ids:
                line_qty = line.quantity if line.quantity > 0.0 else line.product_uom_qty

                cancel_qty += line.product_uom._compute_quantity(
                    line_qty,
                    rec.product_uom,
                    rounding_method="HALF-UP",
                )

            rec.issued_qty = issue_qty
            rec.cancel_qty = cancel_qty

    @api.depends('product_uom_qty', 'issued_qty', 'done_uom_id')
    def _compute_picking_remaining_qty(self):
        """Compute remaining_qty in document UOM, converting from done UOM if needed."""
        for rec in self:
            rec.remaining_qty = rec.product_uom_qty - rec.issued_qty

    @api.model_create_multi
    def create(self, vals_list):
        """
        Batch-safe create method for Material Requisition Items.
        - Sets product_code from product_id if missing.
        - Sets on_hand_qty snapshot from product.
        """
        for vals in vals_list:
            # Set product_code if missing
            if not vals.get("product_code") and vals.get("product_id"):
                product = self.env["product.product"].browse(vals["product_id"])
                vals["product_code"] = product.default_code or False
                # Set on_hand_qty snapshot
                vals["on_hand_qty"] = product.qty_available

        # Call super to actually create records
        return super(MaterialRequisitionItems, self).create(vals_list)

    @api.onchange("product_code", "product_id")
    def onchange_product(self):
        if self.product_code:
            self.product_id = (
                self.env["product.product"]
                .search([("default_code", "=", self.product_code)], limit=1)
                .id
            )
        self.product_uom = self.product_id.uom_id.id

    @api.onchange("product_id")
    def onchange_product_id(self):
        if self.product_id:
            if not self.product_code:
                self.product_code = self.product_id.default_code

    @api.onchange("product_uom")
    def onchange_product_uom(self):
        if self.product_uom:
            self.done_uom_id = self.product_uom.id

    @api.onchange('product_id')
    def _onchange_product_id(self):
        """Set on-hand quantity only when product is selected in UI."""
        if self.product_id:
            self.on_hand_qty = self.product_id.qty_available
        else:
            self.on_hand_qty = 0.0
