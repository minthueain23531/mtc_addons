from odoo import models,fields,api


class AccountJournal(models.Model):
    _inherit = 'account.journal'

    order_type_ids = fields.Many2many('order.type', string='Order Types')
    # is_return_journal = fields.Boolean(string='Return Journal')
