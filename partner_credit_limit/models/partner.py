
from odoo import fields, models


class ResPartner(models.Model):
    _inherit = 'res.partner'

    over_credit = fields.Boolean('Allow Over Credit?')
    credit_limit_from_date = fields.Date('Credit Limit From Date')
    credit_limit_to_date = fields.Date('Credit Limit To Date')