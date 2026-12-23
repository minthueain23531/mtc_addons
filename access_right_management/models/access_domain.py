from odoo import api, fields, models
from odoo.exceptions import ValidationError


class AccessDomain(models.Model):
    _name = 'access.domain'
    _description = 'Access Domain'

    model_id = fields.Many2one(
        'ir.model', string='Model', index=True, required=True, ondelete='cascade')
    model_name = fields.Char(string='Model Name', related='model_id.model', readonly=True, store=True)
    domain = fields.Text(string='Domain', default='[]')

    access_rights_management_id = fields.Many2one('access.rights.management')
