from odoo import models, fields, api, _
from datetime import date, datetime,timedelta

class PurchaseRequest(models.Model):
    _inherit = "purchase.request"

    res_branch_id = fields.Many2one('res.branch',string='Branch')
