from odoo import models, fields, api
from odoo.exceptions import UserError


class PaymentCategory(models.Model):
    _name = "payment.category"
    _description = "Payment Category"

    name = fields.Char('Name', required=True)

    def unlink(self):
        for record in self:
            transaction_count = self.env['payment.request'].search_count([
                ('payment_category_id', '=', record.id)
            ])

            if transaction_count:
                raise UserError(
                    f"You cannot delete '{record.name}' because it is already "
                    f"used in a transaction."
                )

        return super().unlink()