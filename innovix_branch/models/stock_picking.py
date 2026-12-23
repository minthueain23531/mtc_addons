from odoo import models, fields, api, _
from datetime import date, datetime,timedelta

class StockPicking(models.Model):
    _inherit = "stock.picking"

    res_branch_id = fields.Many2one('res.branch',string='Branch')

