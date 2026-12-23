from odoo import models


class AccountReport(models.Model):
    _inherit = 'account.report'

    def _is_multicurrency_revaluation_report(self):
        self.ensure_one()
        revaluation_report = self.env.ref(
            'account_reports.multicurrency_revaluation_report'
        )
        return self == revaluation_report or self.root_report_id == revaluation_report

    def _get_options_domain(self, options, date_scope):
        domain = super()._get_options_domain(options, date_scope)
        if self._is_multicurrency_revaluation_report() and options.get('account_ids'):
            domain.append(('account_id', 'in', options['account_ids']))
        return domain
