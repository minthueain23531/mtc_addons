# -*- coding: utf-8 -*-
from odoo import models, _
from odoo.exceptions import ValidationError


class CashFlowIndirectReportCustomHandler(models.AbstractModel):
    _name = 'account.cash.flow.indirect.report.handler'
    _inherit = 'account.report.custom.handler'
    _description = 'Cash Flow Indirect Report Custom Handler'

    def prepare_custom_report_lines(self, options):
        """Fetch P&L balance using Odoo's report engine with custom filters"""
        pl_report = self.env.ref('account_reports_custom.cash_flow_indirect_format')

        if not pl_report:
            raise ValidationError(_('Invalid Report reference: cash_flow_indirect_format'))

        # ✅ In Odoo 18e, use get_options() instead of _get_options()
        pl_options = pl_report.get_options(options)

        # ✅ Call the standard report engine for lines
        return pl_report._get_lines(
            pl_options,
            all_column_groups_expression_totals=None,
            warnings=None,
        )

    def _dynamic_lines_generator(self, report, options, all_column_groups_expression_totals, warnings=None):
        """Generate dynamic lines for the Cash Flow Indirect Custom Report"""
        datas = self.prepare_custom_report_lines(options)

        # ✅ _get_lines returns a list of dicts
        # Dynamic handler expects [(0, dict), ...]
        return [(0, item) for item in datas]
