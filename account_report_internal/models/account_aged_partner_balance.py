from odoo import models, fields, api

class AgedPartnerBalanceCustomHandler(models.AbstractModel):
    _name = 'account.aged.partner.balance.report.handler'
    _inherit = 'account.aged.partner.balance.report.handler'

    def _get_custom_display_config(self):
        res = super()._get_custom_display_config()
        res['context']['available_order_types'] = self.env['sale.order.type'].search([]).read(['id', 'name'])
        return res

    def _custom_options_initializer(self, report, options, previous_options):
        super()._custom_options_initializer(report, options, previous_options)
        options['order_type_id'] = (previous_options or {}).get('order_type_id')
        options['order_type'] = True

    def _aged_partner_report_custom_engine_common(self, options, internal_type, current_groupby, next_groupby, offset=0, limit=None):
        domain = [('account_id.account_type', '=', internal_type)]
        if options.get('order_type_id'):
            domain.append(('order_type_id', '=', int(options['order_type_id'])))
        return super()._aged_partner_report_custom_engine_common(
            options, internal_type, current_groupby, next_groupby, offset, limit, domain=domain
        )
