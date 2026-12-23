from odoo import models, fields, api, _


class InventoryLine(models.Model):
    _inherit = "stock.inventory.line"

    allow_uom_qty = fields.Char('Secondary On Hand', compute='compute_allow_uom_balance')

    @api.depends('theoretical_qty')
    def compute_allow_uom_balance(self):
        for rec in self:
            result = ''
            qty = rec.theoretical_qty
            allow_uom_ids = rec.product_id.allow_uom_ids
            if allow_uom_ids:
                allow_uom_ids -= rec.product_id.uom_id

            if allow_uom_ids:
                for i in allow_uom_ids:
                    convert_qty = rec.product_uom_id._compute_quantity(qty, i, rounding_method='HALF-UP')
                    result += str(convert_qty) + ' ' + str(i.name) + ' / '
            rec.allow_uom_qty = result
