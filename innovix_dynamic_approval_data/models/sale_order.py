from odoo import api, fields, models

class SaleOrder(models.Model):
    _name = 'sale.order'
    _inherit = ['sale.order','innovix.dynamic.approval.mixin']

    dynamic_approval_state_ids = fields.Many2many('innovix.dynamic.approval.state','innovix_dynamic_approval_so_rel')

