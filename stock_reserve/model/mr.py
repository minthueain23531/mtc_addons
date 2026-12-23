# -*- coding: utf-8 -*-

from odoo import api, fields, models, _


class MaterialRequisition(models.Model):
    _inherit = "material.requisition"

    stock_reserve_ids = fields.Many2many('stock.reserve', string="Reserves", copy=False)

    def prepare_assign_transfer(self):
        res = super(MaterialRequisition, self).prepare_assign_transfer()
        if self.stock_reserve_ids:
            res.update({
                'stock_reserve_ids': [(6, 0, self.stock_reserve_ids.ids)]
            })
        return res
