from odoo import models, fields, api
import copy
from odoo.exceptions import ValidationError


class PurchaseComparison(models.Model):
    _inherit = "purchase.supplier.comparison"

    landed_cost_line = fields.One2many('po.landed.cost', 'psc_id', string="Landed Cost Line")

    @api.onchange('purchase_requisition_ids')
    def set_landed_cost_line(self):
        self.landed_cost_line = [(5, 0, 0)]  # Clear current lines
        cost_lines = self.env['po.landed.cost']

        for pr in self.purchase_requisition_ids:
            for l in pr.landed_cost_line:
                # Copy without saving (in-memory), omit psc_id
                copy_vals = l.copy_data()[0]  # .copy_data() returns a list of dicts
                copy_vals.pop('psc_id', None)  # Remove psc_id if exists
                new_line = self.env['po.landed.cost'].new(copy_vals)
                cost_lines += new_line

        self.landed_cost_line = cost_lines


class LandedCost(models.Model):
    _inherit = "po.landed.cost"

    psc_id = fields.Many2one('purchase.supplier.comparison', string="PSC ID")
