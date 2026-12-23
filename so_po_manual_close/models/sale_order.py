from odoo import api, fields, models, _
from odoo.exceptions import ValidationError


class SaleOrder(models.Model):
    _inherit = 'sale.order'

    is_closed = fields.Boolean()

    def check_full_shipping_status(self):
        res = super().check_full_shipping_status()
        return res or self.is_closed

    def check_to_close_so(self):
        return not self.env['packing.lists'].search([('sale_order_id', '=', self.id), ('state', '=', 'draft')])

    def action_close(self):
        if not self.env.context.get('skip_close_reason'):
            self.ensure_one()
            return self._open_reason_dialog('close')
        for rec in self:
            if not rec.check_to_close_so():
                raise ValidationError('Unable to Close. Transaction is not even Done.')
            rec.is_closed = True
            rec.order_line.action_close()

    def action_close_to_open(self):
        for rec in self:
            rec.is_closed = False
            rec.order_line.action_close_to_open()


class SaleOrderLine(models.Model):
    _inherit = 'sale.order.line'

    is_closed = fields.Boolean()

    def not_allow_generate(self):
        res = super().not_allow_generate()
        return res or self.is_closed

    def check_is_closed(self):
        res = super().check_is_closed()
        return res or self.is_closed

    def action_close(self):
        if not self.env.context.get('skip_close_reason'):
            self.ensure_one()
            return self.action_close_with_reason_dialog()
        for rec in self:
            rec.is_closed = True
            close_count = len(rec.order_id.order_line.filtered(lambda x: x.is_closed))
            if close_count == len(rec.order_id.order_line):
                if not rec.order_id.check_to_close_so():
                    raise ValidationError('Unable to Close. Transaction is not even Done.')
                rec.order_id.is_closed = True

    def action_close_to_open(self):
        for rec in self:
            rec.is_closed = False
            rec.order_id.is_closed = False
