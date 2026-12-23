from odoo import models,fields,api



class SaleOrder(models.Model):
    _inherit = 'sale.order'

    exchange_rate = fields.Float(compute='_compute_exchange_rate', string='Exchange Rate', store=True)

    @api.depends('currency_id', 'date_order')
    def _compute_exchange_rate(self):
        for rec in self:
            if self.env.company.currency_id == rec.currency_id:
                rec.exchange_rate = 1
            else:
                rec.exchange_rate = rec.currency_id._convert(1, self.env.company.currency_id, rec.company_id,
                                                              (rec.date_order or fields.Datetime.now()).date())