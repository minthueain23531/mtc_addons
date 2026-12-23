from odoo import models, fields, api, _
from datetime import date, datetime,timedelta

class SaleOrder(models.Model):
    _inherit = "sale.order"

    branch_id = fields.Many2one('res.branch',string='Branch')

    def _prepare_invoice(self):
        """Extend to add branch to invoice"""
        invoice_vals = super()._prepare_invoice()
        invoice_vals.update({
            'res_branch_id': self.branch_id.id,
        })
        return invoice_vals

class SaleOrderLine(models.Model):
    _inherit = "sale.order.line"

    @api.depends('order_id.partner_id', 'product_id')
    def _compute_analytic_distribution(self):
        super(SaleOrderLine, self)._compute_analytic_distribution()

        for line in self:
            if not line.display_type and (not line.analytic_distribution or line.analytic_distribution == {}):
                branch = line.order_id.branch_id
                if branch and branch.analytic_distribution:
                    line.analytic_distribution = dict(branch.analytic_distribution)
