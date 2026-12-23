from odoo import api, fields, models
from odoo.exceptions import ValidationError


class AccountMove(models.Model):
    _inherit = 'account.move'

    packing_lists_id = fields.Many2one('packing.lists', string='Packing')

    def button_cancel(self):
        for rec in self:
            if rec.packing_lists_id:
                rec.packing_lists_id.move_id = None
        res = super().button_cancel()
        return res


class AccountMoveLine(models.Model):
    _inherit = 'account.move.line'

    packing_list_line_id = fields.Many2one('packing.lists.line', string="Packing Line ID")

    def unlink(self):
        if self.packing_list_line_id:
            raise ValidationError("Not Allow to remove line that related with Packing List")
        return super(AccountMoveLine, self).unlink()
