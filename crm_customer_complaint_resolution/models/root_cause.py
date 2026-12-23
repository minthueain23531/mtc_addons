from odoo import models, fields, api


class RootCause(models.Model):
    _name = "root.cause"
    _inherit = ['mail.thread']
    _description = "Root Cause"

    name = fields.Char('Name', required=True)