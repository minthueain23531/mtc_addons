from odoo import models,fields,api

class MrpRoutingWorkCenter(models.Model):
    _inherit ='mrp.routing.workcenter'

    order_type_id = fields.Many2one('order.type',string='Type')