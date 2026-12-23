from odoo import fields, models, api, _
from odoo.exceptions import ValidationError, UserError
from collections import defaultdict
from odoo.tools.float_utils import float_repr



class PurchaseRequest(models.Model):
    _inherit = "purchase.request"

    mr_ids = fields.Many2many(
        "material.requisition",
        string="MR ID",
    )
    mi_ids = fields.Many2many('material.inquiry', string="MI ID")
    mi_ref = fields.Char(string="MI Reference")
    mr_type = fields.Selection(
        [('mr', 'Material Requisition'), ('mi', 'Material Inquiry')],
        default="mr",
    )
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
    mr_line_ids = fields.One2many(
        "material.requisition.items",
        compute="_compute_mr_line_ids",
        string="MR Lines"
    )
    request_type_ids = fields.Many2many(
        'mr.request.type',
        string="Request Type",
        compute="_compute_request_type_id",
        store=False,
    )
    backup_data_ref = fields.Char(string="Back Data Ref", tracking=True)
    location_dest_id = fields.Many2one(
        "stock.location",
        string="Destination Location",
        domain="[('usage', '=', 'internal')]",
        compute="_compute_location_dest_id",
        store=True,
    )
    @api.depends("mr_ids", "mr_ids.location_dest_id")
    def _compute_location_dest_id(self):
        for rec in self:
            rec.location_dest_id = rec.mr_ids[:1].location_dest_id

    @api.depends('mr_ids', 'mr_ids.request_type_id')
    def _compute_request_type_id(self):
        for rec in self:
            rec.request_type_ids = rec.mapped('mr_ids.request_type_id')

    def _compute_mr_line_ids(self):
        for rec in self:
            # gather all lines from linked MR records
            lines = rec.mr_ids.mapped('line_ids')
            rec.mr_line_ids = lines

    @api.depends("request_line_ids.qty", "request_line_ids.unit")
    def _compute_total_qty_by_uom(self):
        """
        Compute total quantities grouped by UOM across all request_line_ids lines.
        """
        for request in self:
            totals = defaultdict(float)
            for line in request.request_line_ids:
                if line.unit:
                    totals[line.unit.display_name] += line.qty
            precision = self.env['decimal.precision'].precision_get(
                'Product Unit of Measure'
            )
            # Prepare a nice string to display
            request.total_qty_by_uom = ", ".join(
                [
                    f"{float_repr(qty, precision)} {unit}"
                    for unit, qty in totals.items()
                ]
            )

    @api.depends("request_line_ids")
    def _compute_total_qty_by_base(self):
        for request in self:
            totals = defaultdict(float)
            for line in request.request_line_ids:
                if line.base_uom_name:
                    totals[line.base_uom_name] += line.base_qty

            precision = self.env['decimal.precision'].precision_get(
                'Product Unit of Measure'
            )

            request.total_qty_by_base = ", ".join(
                [
                    f"{float_repr(base_qty, precision)} {base_uom}"
                    for base_uom, base_qty in totals.items()
                ]
            )

    @api.onchange("order_type")
    def _onchange_order_type(self):
        self.mr_ids = [(5, 0, 0)]
        domain = [("register_to_pr", "=", True)]
        if self.order_type:
            domain.append(("order_type", "=", self.order_type.id))
        return {"domain": {"mr_ids": domain}}

    @api.constrains("mr_ids")
    def _check_unique_mr(self):
        for rec in self:
            for mr in rec.mr_ids:
                prs = self.search([("id", "!=", rec.id), ("mr_ids", "in", mr.id)])
                if prs:
                    raise ValidationError(
                        f"Material Requisition {mr.name} is already linked to another Purchase Request."
                    )

    order_type = fields.Many2one("order.type", string="Order Type")

    @api.constrains("order_type", "mr_ids")
    def _check_order_type_constraint(self):
        for rec in self:
            for mr in rec.mr_ids:
                if rec.order_type and mr.order_type and rec.order_type != mr.order_type:
                    raise ValidationError(
                        f"MR {mr.name} has a different Order Type ({mr.order_type.name}) than the selected Order Type ({rec.order_type.name})."
                    )

    @api.model_create_multi
    def create(self, vals_list):
        """
        Override create to generate request lines from linked Material Requisition.
        """
        records = super(PurchaseRequest, self).create(vals_list)
        for record in records:
            record._generate_request_lines_from_mr()
        return records

    def write(self, vals):
        res = super(PurchaseRequest, self).write(vals)
        for request in self:
            if "mr_ids" in vals:  # regenerate lines if MR changes
                # request.flush()  # ensure mr_ids are written
                request.flush_model(["mr_ids"])
                request._generate_request_lines_from_mr()
        return res

    def _generate_request_lines_from_mr(self):
        """Generate PR lines based on selected MR(s)."""
        for request in self:
            if not request.mr_ids:
                return
            lines = []
            mi_names = []
            first_branch = request.mr_ids[0].branch_id
            for mr in request.mr_ids:
                if mr.branch_id != first_branch:
                    # reset selection to avoid inconsistent state
                    request.mr_ids = [(5, 0, 0)]
                    request.res_branch_id = False
                    raise ValidationError(_(
                        "You cannot select Material Requests from different branches.\n"
                        "Selected branches: %s and %s"
                    ) % (first_branch.name, mr.branch_id.name))

                request.res_branch_id = first_branch.id

                if mr.mi_ids:
                    mi_names += mr.mi_ids.mapped("name")

                for item in mr.line_ids:
                    qty = item.product_uom_qty - item.issued_qty
                    if qty > 0:
                        lines.append(
                            (
                                0,
                                0,
                                {
                                    "product_code": item.product_code,
                                    "product_id": item.product_id.id,
                                    "qty": qty,
                                    "unit": item.product_uom.id,
                                    "description": item.description,
                                    "remark": item.remark,
                                    "date": mr.required_date or False,
                                    "mr_id": mr.id,
                                    "location_dest_id": mr.location_dest_id.id,
                                },
                            )
                        )
            request.request_line_ids = [(5, 0, 0)] + lines
            request.mi_ref = ", ".join(set(mi_names)) if mi_names else False
    # @api.model
    # def create(self, vals):
    #     request = super(PurchaseRequest, self).create(vals)
    #     if request.mr_type == 'mr':
    #         request._generate_request_lines_from_mr()
    #     elif request.mr_type == 'mi':
    #         request._generate_request_lines_from_mi()
    #     return request

    # def write(self, vals):
    #     res = super(PurchaseRequest, self).write(vals)
    #     for request in self:
    #         if request.mr_type == 'mr' and ("mr_ids" in vals or "mr_type" in vals):
    #             request._generate_request_lines_from_mr()
    #         elif request.mr_type == 'mi' and ("mi_ids" in vals or "mr_type" in vals):
    #             request._generate_request_lines_from_mi()
    #     return res
    #
    # def _generate_request_lines_from_mi(self):
    #     """
    #     This method computes `request_line_ids` based on the material inquiry items
    #     related to the selected MI IDs.
    #     """
    #     for request in self:
    #         self.request_line_ids = [(5, 0, 0)]
    #         lines = []
    #         for mi in request.mi_ids:
    #             for item in mi.line_ids:
    #                 lines.append(
    #                     (
    #                         0,
    #                         0,
    #                         {
    #                             "product_code": item.product_code,
    #                             "product_id": item.product_id.id,
    #                             "qty": item.qty,
    #                             "unit": item.product_uom_id.id,
    #                             "description": item.product_description,
    #                             # "remark": item.remark,
    #                             "date": mi.date
    #                             if mi.date
    #                             else False,
    #                             "mi_id": mi.id,
    #                         },
    #                     )
    #                 )
    #                 request.request_line_ids = [(5, 0, 0)] + lines

    # def _generate_request_lines_from_mr(self):
    #     """
    #     This method computes `request_line_ids` based on the material requisition items
    #     related to the selected MR IDs.
    #     """
    #     for request in self:
    #         self.request_line_ids = [(5, 0, 0)]
    #         lines = []
    #         for mr in request.mr_ids:
    #             for item in mr.line_ids:
    #                 qty = item.product_uom_qty - item.issued_qty
    #                 if qty > 0.0:
    #                     lines.append(
    #                         (
    #                             0,
    #                             0,
    #                             {
    #                                 "product_code": item.product_code,
    #                                 "product_id": item.product_id.id,
    #                                 "qty": item.product_uom_qty - item.issued_qty,
    #                                 "unit": item.product_uom.id,
    #                                 "description": item.description,
    #                                 "remark": item.remark,
    #                                 "date": mr.required_date
    #                                 if mr.required_date
    #                                 else False,
    #                                 "mr_id": mr.id,
    #                             },
    #                         )
    #                     )
    #         request.request_line_ids = [(5, 0, 0)] + lines

    @api.onchange("mr_ids")
    def _onchange_mr_ids(self):
        """
        - Populate request_line_ids from MR lines.
        - Carry MI references from MR(s) into mi_ref (comma-separated).
        """
        for request in self:
            if not request.mr_ids:
                return
            lines = []
            mi_names = []

            first_branch = request.mr_ids[0].branch_id
            for mr in request.mr_ids:
                if mr.branch_id != first_branch:
                    # reset selection to avoid inconsistent state
                    request.mr_ids = [(5, 0, 0)]
                    request.res_branch_id = False
                    raise ValidationError(_(
                        "You cannot select Material Requests from different branches.\n"
                        "Selected branches: %s and %s"
                    ) % (first_branch.name, mr.branch_id.name))

                request.res_branch_id = first_branch.id

                # collect MI references
                if mr.mi_ids:
                    mi_names += mr.mi_ids.mapped("name")

                # collect request lines from MR lines
                for item in mr.line_ids:
                    qty = item.product_uom_qty - item.issued_qty
                    if qty > 0.0:
                        lines.append(
                            (
                                0,
                                0,
                                {
                                    "product_code": item.product_code,
                                    "product_id": item.product_id.id,
                                    "qty": qty,
                                    "unit": item.product_uom.id,
                                    "description": item.description,
                                    "remark": item.remark,
                                    "date": mr.required_date or False,
                                    "mr_id": mr.id,
                                    "location_dest_id": mr.location_dest_id.id,
                                },
                            )
                        )

            # Only reset if we actually have lines
            if lines:
                request.request_line_ids = [(5, 0, 0)] + lines

            # Update MI Reference (comma-separated, unique values)
            request.mi_ref = ", ".join(set(mi_names)) if mi_names else False

    # @api.onchange("mi_ids")
    # def _onchange_mi_ids(self):
    #     """
    #     This method computes `request_line_ids` based on the material inquiry items
    #     related to the selected MI IDs.
    #     """
    #     for request in self:
    #         self.request_line_ids = [(5, 0, 0)]
    #         lines = []
    #         for mi in request.mi_ids:
    #             for item in mi.line_ids:
    #                 lines.append(
    #                     (
    #                         0,
    #                         0,
    #                         {
    #                             "product_code": item.product_code,
    #                             "product_id": item.product_id.id,
    #                             "qty": item.qty,
    #                             "unit": item.product_uom_id.id,
    #                             "description": item.product_description,
    #                             # "remark": item.remark,
    #                             "date": mi.date
    #                             if mi.date
    #                             else False,
    #                             "mi_id": mi.id,
    #                         },
    #                     )
    #                 )
    #                 request.request_line_ids = [(5, 0, 0)] + lines

# ===============for report_py3o===========================================
    def get_mr_ids(self):
        for rec in self:
            mr_id_list = rec.mr_ids.mapped('name')
            return ", ".join(mr_id_list) if mr_id_list else ""


class PurchaseRequestLine(models.Model):
    _inherit = "purchase.request.line"

    mr_id = fields.Many2one("material.requisition", string="MR ID")
    mi_id = fields.Many2one("material.inquiry", string="MI ID")
    date = fields.Date("Date")
