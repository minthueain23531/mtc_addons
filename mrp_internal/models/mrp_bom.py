from odoo import models,fields,api


class MrpBomInternal(models.Model):
    _inherit = 'mrp.bom'

    order_type_id = fields.Many2one('order.type',string='Type')


class MrpBomLine(models.Model):
    _inherit = 'mrp.bom.line'

    remark = fields.Char('Remark')
