from odoo import models,fields,api


class AccountMove(models.Model):
    _inherit = 'account.move'

    realized_gain_loss_id = fields.Many2one('realized.account.transfer', string="Realized Gain Loss Transfer")