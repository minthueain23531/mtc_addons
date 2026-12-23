from odoo import fields, models


class ResConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'

    exchange_valuation_asset_account_id = fields.Many2one(
        related='company_id.exchange_valuation_asset_account_id',
        readonly=False,
    )
    exchange_valuation_liability_account_id = fields.Many2one(
        related='company_id.exchange_valuation_liability_account_id',
        readonly=False,
    )
    unrealized_exchange_loss_account_id = fields.Many2one(
        related='company_id.unrealized_exchange_loss_account_id',
        readonly=False,
    )
    unrealized_exchange_gain_account_id = fields.Many2one(
        related='company_id.unrealized_exchange_gain_account_id',
        readonly=False,
    )
