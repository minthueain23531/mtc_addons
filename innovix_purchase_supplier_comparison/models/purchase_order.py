from odoo import models, fields, api, _
from odoo.exceptions import ValidationError

class PurchaseOrder(models.Model):
    _inherit = "purchase.order"

    psc_no = fields.Char(string="PSC No", compute='_compute_psc_info', store=True)
    psc_date = fields.Char(string="PSC Date", compute='_compute_psc_info', store=True)
    mr_names = fields.Char(
        string="MR No.",
        compute="_compute_mr_names",
        store=True,
    )
    mi_names = fields.Char(
        string="MI No.",
        compute="_compute_mi_names",
        store=True,
    )

    @api.depends(
        "requisition_id",
        "requisition_id.purchase_request_ids",
        "requisition_id.purchase_request_ids.mr_ids",
        "requisition_id.purchase_request_ids.mr_ids.name",
    )
    def _compute_mr_names(self):
        for order in self:
            if not order.requisition_id:
                order.mr_names = ""
                continue

            mrs = order.requisition_id.purchase_request_ids.mapped(
                "mr_ids"
            )

            order.mr_names = ", ".join(
                mrs.mapped("name")
            )

    @api.depends(
        "requisition_id",
        "requisition_id.purchase_request_ids",
        "requisition_id.purchase_request_ids.mr_ids",
        "requisition_id.purchase_request_ids.mr_ids.mi_ids",
        "requisition_id.purchase_request_ids.mr_ids.mi_ids.name",
    )
    def _compute_mi_names(self):
        for order in self:
            if order.requisition_id:
                mis = order.requisition_id.purchase_request_ids.mapped(
                    "mr_ids.mi_ids"
                )
                order.mi_names = ", ".join(mis.mapped("name"))
            else:
                order.mi_names = ""

    def _get_picking_type_from_requisition(self):
        self.ensure_one()

        request_lines = self.requisition_id.purchase_request_ids.mapped('request_line_ids')
        locations = request_lines.mapped('location_dest_id')

        if not locations:
            return False

        if len(locations) > 1:
            raise ValidationError("Request lines have different destination locations.")

        return self.env['stock.picking.type'].search([
            ('code', '=', 'incoming'),
            ('warehouse_id.company_id', '=', self.company_id.id),
            ('default_location_dest_id', '=', locations.id),
        ], limit=1)

    @api.onchange('requisition_id', 'company_id')
    def _onchange_requisition_id(self):
        super()._onchange_requisition_id()
        if self.requisition_id:
            picking_type = self._get_picking_type_from_requisition()
            if picking_type:
                self.picking_type_id = picking_type

    @api.model_create_multi
    def create(self, vals_list):
        orders = super().create(vals_list)
        for order in orders.filtered('requisition_id'):
            picking_type = order._get_picking_type_from_requisition()
            if picking_type:
                order.picking_type_id = picking_type
        return orders

    @api.depends(
        "requisition_id",
    )
    def _compute_psc_info(self):
        for order in self:
            order.psc_no = ""
            order.psc_date = ""

            if order.requisition_id:
                comparison = self.env["purchase.supplier.comparison"].search(
                    [
                        (
                            "picked_purchase_requisition_id",
                            "=",
                            order.requisition_id.id,
                        )
                    ],
                    limit=1,
                )

                if comparison:
                    order.psc_no = comparison.name or str(comparison.id)

                    if comparison.date:
                        order.psc_date = comparison.date.strftime("%Y-%m-%d")

class PurchaseOrderLine(models.Model):
    _inherit = 'purchase.order.line'

    shipment_date = fields.Date(string="Shipment Date",compute='_compute_shipment_date')

    @api.depends('order_id.requisition_id')
    def _compute_shipment_date(self):
        for line in self:
            shipment_date = False
            if line.order_id.requisition_id:
                comparison = self.env['purchase.supplier.comparison'].search(
                    [('picked_purchase_requisition_id', '=', line.order_id.requisition_id.id)],
                    limit=1, order="id desc"
                )
                if comparison:
                    shipment_date = comparison.shipment_date
            line.shipment_date = shipment_date