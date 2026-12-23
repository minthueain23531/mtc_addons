from odoo import fields, models


class ResConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'

    expired_stock_back_date = fields.Datetime(
        related='company_id.expired_stock_back_date',
        readonly=False,
    )
    stock_back_date_method = fields.Selection(
        related='company_id.stock_back_date_method',
        readonly=False,
    )
