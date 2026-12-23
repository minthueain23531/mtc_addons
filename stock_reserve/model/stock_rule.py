from odoo import api, fields, models, _
from dateutil.relativedelta import relativedelta


class StockRule(models.Model):
    _inherit = 'stock.rule'

    def _prepare_mo_vals(self, product_id, product_qty, product_uom, location_dest_id, name, origin, company_id, values, bom):
        res = super()._prepare_mo_vals(product_id, product_qty, product_uom, location_dest_id, name, origin, company_id, values, bom)
        sale_context = self._context.get('params')
        if sale_context:
            if sale_context.get('action'):
                if sale_context['action'] == 'sales':
                    sale_id = self.env['sale.order'].search([('name', '=', origin)])
                    if sale_id:
                        if sale_id.stock_reserve_ids:
                            mrp_users = self.env.ref('mrp.group_mrp_user').users
                            if mrp_users:
                                reserve_nos = ','.join([i.name for i in sale_id.stock_reserve_ids])
                                msg = f"{reserve_nos} is ready to use at MO."
                                self.env['res.users']._notify_channel('info', msg, 'RESERVE TESTING NOTIFICATION', False, mrp_users.partner_id, action=None, params=None, model='sale.order', res_id=sale_id.id)
        return res
