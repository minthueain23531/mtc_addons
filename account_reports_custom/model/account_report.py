from odoo import models,fields, _, api
from odoo.exceptions import UserError
from io import BytesIO
import xlsxwriter
from odoo.tools import format_date
import io
import base64
from PIL import Image as PILImage
from odoo.tools import config, date_utils, get_lang, float_compare, float_is_zero
import markupsafe
import re
from odoo import http
from urllib.parse import urlparse
from odoo.tools.misc import formatLang, format_date, xlsxwriter


class AccountReportLine(models.Model):
    _inherit = 'account.report.line'

    hide_line = fields.Boolean(string="Hide Line", default=False)


class AccountReportInherit(models.Model):
    _inherit = 'account.report'

    def _get_options_domain(self, options, date_scope):
        domain = super()._get_options_domain(options, date_scope)
        multicurrency_revaluation_report = self.env.ref(
            'account_reports.multicurrency_revaluation_report'
        )
        if self == multicurrency_revaluation_report and options.get('account_ids'):
            domain.append(('account_id', 'in', options['account_ids']))
        return domain

    def _get_lines(self, options, all_column_groups_expression_totals=None, warnings=None):
        # Call the original _get_lines method
        lines = super()._get_lines(options, all_column_groups_expression_totals, warnings)

        # Filter out lines where hide_line is True
        filtered_lines = []
        for line in lines:
            # Extract report_line_id from the columns list
            report_line_id = None
            if line.get('columns'):
                for column in line.get('columns'):
                    if column.get('report_line_id'):
                        report_line_id = column.get('report_line_id')
                        break  # Exit the loop once report_line_id is found

            # If report_line_id is found, check the hide_line field
            if report_line_id:
                report_line = self.env['account.report.line'].browse(report_line_id)
                if not report_line.hide_line:
                    filtered_lines.append(line)
            else:
                # If no report_line_id is found, include the line by default
                filtered_lines.append(line)

        return filtered_lines
