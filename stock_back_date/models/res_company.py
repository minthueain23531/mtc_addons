from odoo import fields, models


class ResCompany(models.Model):
    _inherit = "res.company"

    expired_stock_back_date = fields.Datetime(
        string='Backdate Authorization Expires At',
        help='Users cannot validate backdated stock operations after this date and time.',
    )
    stock_back_date_method = fields.Selection(
        selection=[
            ('month', 'Current Month'),
            ('year', 'Current Year'),
        ],
        string='Allowed Backdate Period',
        default='month',
        required=True,
    )
