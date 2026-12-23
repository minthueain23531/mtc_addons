from odoo import api, fields, models, _
from odoo.exceptions import ValidationError


class PurchaseOrder(models.Model):
    _inherit = 'purchase.order'

    is_closed = fields.Boolean()

    def check_to_close_po(self):
        return not self.env['packing.lists'].search([('purchase_order_id', '=', self.id), ('state', '=', 'draft')])

    def action_close(self):
        for rec in self:
            if not rec.check_to_close_po():
                raise ValidationError('Unable to Close. Transaction is not even Done.')
            rec.is_closed = True
            rec.order_line.action_close()

    def action_close_to_open(self):
        for rec in self:
            rec.is_closed = False
            rec.order_line.action_close_to_open()


class PurchaseOrderLine(models.Model):
    _inherit = 'purchase.order.line'

    is_closed = fields.Boolean()

    def is_allow(self):
        res = super().is_allow()
        return res and not self.is_closed

    def check_is_closed(self):
        res = super().check_is_closed()
        return res or self.is_closed

    def action_close(self):
        for rec in self:
            rec.is_closed = True
            close_count = len(rec.order_id.order_line.filtered(lambda x: x.is_closed))
            if close_count == len(rec.order_id.order_line):
                if not rec.order_id.check_to_close_po():
                    raise ValidationError('Unable to Close. Transaction is not even Done.')
                rec.order_id.is_closed = True

    def action_close_to_open(self):
        for rec in self:
            rec.is_closed = False
            rec.order_id.is_closed = False
