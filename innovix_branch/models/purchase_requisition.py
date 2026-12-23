from odoo import models, fields, api, _
from datetime import date, datetime,timedelta
from odoo.exceptions import ValidationError

class PurchaseAgreement(models.Model):
    _inherit = "purchase.requisition"

    res_branch_id = fields.Many2one('res.branch', string='Branch', compute="_get_branch_id", store=True)

    @api.depends('purchase_request_ids.res_branch_id', 'purchase_request_ids.order_type')
    def _get_branch_id(self):
        for rec in self:
            branch_ids = rec.purchase_request_ids.mapped('res_branch_id')
            order_types = rec.purchase_request_ids.mapped('order_type')

            if branch_ids and len(set(branch_ids.ids)) == 1 and len(set(order_types)) == 1:
                rec.res_branch_id = branch_ids[0]
            else:
                rec.res_branch_id = False

    @api.constrains('purchase_request_ids')
    def _check_consistent_request_branches(self):
        for rec in self:
            if rec.purchase_request_ids:
                branch_ids = rec.purchase_request_ids.mapped('res_branch_id')
                order_types = rec.purchase_request_ids.mapped('order_type')

                if len(set(branch_ids.ids)) > 1:
                    raise ValidationError(
                        _("All Purchase Requests must have the same Branch to be linked with a Purchase Agreement."))

                if len(set(order_types)) > 1:
                    raise ValidationError(
                        _("All Purchase Requests must have the same Order Type to be linked with a Purchase Agreement."))
