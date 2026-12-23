from odoo import models, fields, api, _
from odoo.exceptions import UserError, ValidationError
from odoo.addons.dynamic_sequence_by_model.dynamic_sequence_by_model import get_dynamic_sequence



class PurchaseOrder(models.Model):
    _inherit = "purchase.order"

    partner_type_id = fields.Many2one(
        'res.partner.type',
        string='Partner Type',
        related='partner_id.partner_type_id',
        store=True,
        readonly=True
    )
