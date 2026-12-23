from odoo import models, fields


class StockMove(models.Model):
    _inherit = "stock.move"

    mr_item_id = fields.Many2one("material.requisition.items", string="MR Item ID")

    employee_name = fields.Char(string="Employee Name",readonly=False)