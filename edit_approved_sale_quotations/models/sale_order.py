from odoo import api, fields, models, _


class SaleOrder(models.Model):
    _inherit = 'sale.order'

    group_edit_approved_quotation = fields.Boolean(
        string="Can Edit Approved Quotation",
        compute="_compute_group_edit_approved_quotation",
    )
    can_edit = fields.Boolean("Can Edit", default=False, copy=False)

    @api.depends_context('uid')
    def _compute_group_edit_approved_quotation(self):
        has_group = self.env.user.has_group(
            'edit_approved_sale_quotations.group_edit_approved_quotation'
        )
        for order in self:
            order.group_edit_approved_quotation = has_group

    @api.model_create_multi
    def create(self, vals_list):
        vals_list = [{**vals, "can_edit": False} for vals in vals_list]
        return super().create(vals_list)

    def write(self, vals):
        vals = {**vals, "can_edit": False}
        return super().write(vals)