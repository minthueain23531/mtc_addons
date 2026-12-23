from odoo import models, fields, api, _

class StockPicking(models.Model):
    _inherit = "stock.picking"

    mr_id = fields.Many2one("material.requisition", string="MR ID")
    request_type_id = fields.Many2one('mr.request.type', string="Request Type")
    order_type_id = fields.Many2one(
        "order.type", string="Order Type"
    )

    department_id = fields.Many2one(
        "hr.department",
        string="Department"
    )

    order_type_name = fields.Char(
        related="order_type_id.name",
        string="Order Type Name",
        store=True,
        readonly=True,
    )