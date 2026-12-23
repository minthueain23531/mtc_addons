from odoo import models,fields,api


class AccountMove(models.Model):
    _inherit = 'account.move'

    delivery_address = fields.Char('Address',related='partner_id.contact_address_complete')

