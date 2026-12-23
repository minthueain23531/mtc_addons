from odoo import http,_
from odoo.addons.web.controllers.report import ReportController
from odoo.exceptions import ValidationError


class Report(ReportController):

    def _check_approval_for_report_download(self):
        request.env['innovix.report.approval'].search_count([('report_ids')])
    @http.route()
    def report_download(self, data, context=None, token=None, readonly=True):
        self._check_approval_for_report_download()
        return super(Report, self).report_download(data, context, token, readonly)
