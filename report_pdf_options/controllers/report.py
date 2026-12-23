# -*- coding: utf-8 -*-

from urllib.parse import quote
from odoo import http
from odoo.http import content_disposition, request
from odoo.tools.safe_eval import safe_eval, time

from odoo.addons.web.controllers.report import ReportController as WebReportController


class ReportController(WebReportController):
    def _sanitize_filename(self, filename):
        return filename.replace('/', '-').replace('\\', '-')

    def _get_report_filename(self, reportname, docids=None, extension='pdf'):
        report = request.env['ir.actions.report']._get_report_from_name(reportname)
        filename = "%s.%s" % (report.name, extension)

        if docids:
            ids = [int(docid) for docid in docids.split(',') if docid.isdigit()]
            records = request.env[report.model].browse(ids)
            if report.print_report_name and len(records) == 1:
                report_name = safe_eval(report.print_report_name, {'object': records, 'time': time})
                filename = "%s.%s" % (report_name, extension)
        return self._sanitize_filename(filename)

    @http.route([
        '/report/<converter>_named/<reportname>/<docids>',
    ], type='http', auth='user', website=True, readonly=True)
    def report_named_redirect(self, reportname, docids=None, converter=None, **data):
        extension_by_converter = {
            'pdf': 'pdf',
            'text': 'txt',
        }
        extension = extension_by_converter.get(converter)
        if not extension:
            return super().report_routes(reportname, docids=docids, converter=converter, **data)

        filename = self._get_report_filename(reportname, docids, extension)
        redirect_url = '/report/%s_named/%s/%s/%s' % (
            converter,
            reportname,
            docids,
            quote(filename, safe=''),
        )
        query_string = request.httprequest.query_string.decode()
        if query_string:
            redirect_url = "%s?%s" % (redirect_url, query_string)
        return request.redirect(redirect_url)

    @http.route([
        '/report/<converter>_named/<reportname>/<docids>/<path:filename>',
    ], type='http', auth='user', website=True, readonly=True)
    def report_named_routes(self, reportname, docids=None, converter=None, filename=None, **data):
        response = super().report_routes(reportname, docids=docids, converter=converter, **data)
        if filename:
            response.headers['Content-Disposition'] = content_disposition(
                filename,
                disposition_type='inline',
            )
        return response

    @http.route([
        '/report/<converter>_download_named/<reportname>/<docids>',
    ], type='http', auth='user', website=True, readonly=True)
    def report_named_download(self, reportname, docids=None, converter=None, **data):
        extension_by_converter = {
            'pdf': 'pdf',
            'text': 'txt',
        }
        extension = extension_by_converter.get(converter)
        response = super().report_routes(reportname, docids=docids, converter=converter, **data)
        if extension:
            filename = self._get_report_filename(reportname, docids, extension)
            response.headers['Content-Disposition'] = content_disposition(filename)
        return response
