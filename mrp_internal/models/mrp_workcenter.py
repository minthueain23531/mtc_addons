from odoo import models,fields,api


class MrpWorkcenter(models.Model):
    _inherit='mrp.workcenter'

    order_type_id = fields.Many2one('order.type',string='Type')