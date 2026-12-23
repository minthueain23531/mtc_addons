# -*- coding: utf-8 -*-

from odoo import http
from odoo.http import request


class MRRequestCompareReportController(http.Controller):

    # ============================================================
    # Preview
    # ============================================================

    @http.route(
        '/mr_request_compare_report/preview',
        type='http',
        auth='user',
        methods=['GET'],
    )
    def mr_request_compare_report_preview(self, wizard_id, **kwargs):

        try:
            wizard_id = int(wizard_id)
        except (TypeError, ValueError):
            return request.not_found()

        wizard = request.env[
            'mr.request.compare.report'
        ].browse(wizard_id).exists()

        if not wizard:
            return request.not_found()

        if wizard.create_uid != request.env.user:
            return request.not_found()

        report_lines = wizard.get_data()

        return request.render(
            'innovix_material_requisition.mr_request_compare_report_preview',
            {
                'wizard': wizard,
                'report_lines': report_lines,
                'report_count': len(report_lines),
            }
        )


    # ============================================================
    # XLSX Download
    # ============================================================

    @http.route(
        '/mr_request_compare_report/download/excel',
        type='http',
        auth='user',
        methods=['GET'],
    )
    def download_excel(
        self,
        id,
        model,
        report_name=None,
        **kwargs
    ):

        try:
            wizard_id = int(id)
        except (TypeError, ValueError):
            return request.not_found()

        if model != 'mr.request.compare.report':
            return request.not_found()

        wizard = request.env[
            'mr.request.compare.report'
        ].browse(wizard_id).exists()

        if not wizard:
            return request.not_found()

        if wizard.create_uid != request.env.user:
            return request.not_found()

        # Create empty XLSX response
        response = request.make_response(
            b'',
            headers=[
                (
                    'Content-Type',
                    'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
                ),
                (
                    'Content-Disposition',
                    'attachment; filename="%s.xlsx"'
                    % (
                        report_name or 'MR Request Compare Report'
                    ),
                ),
            ],
        )

        # Generate XLSX into response
        wizard.get_xlsx(response)

        return response