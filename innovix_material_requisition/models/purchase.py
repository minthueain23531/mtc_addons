from odoo import models, fields, api, _


class PurchaseOrder(models.Model):
    _inherit = "purchase.order"

    mr_line_ids = fields.Many2many(
        "material.requisition.items", 'quotation_mr_line_rel', 'quotation_id', 'mr_line_id',
        compute="_compute_mr_line_ids",
        string="MR Lines"
    )

    @api.onchange('requisition_id')
    @api.depends('requisition_id')
    def _compute_mr_line_ids(self):
        for rec in self:
            # gather all lines from linked MR records
            lines = rec.requisition_id.purchase_request_ids.mapped('mr_line_ids')
            rec.mr_line_ids = [(6, 0, lines.ids)]
