# -*- coding: utf-8 -*-

from odoo import http
from odoo.http import request


class PurchaseDetailReportController(http.Controller):

    # ============================================================
    # Preview
    # ============================================================

    @http.route(
        '/purchase_detail_report/preview',
        type='http',
        auth='user',
        methods=['GET'],
    )
    def purchase_detail_preview(self, wizard_id, **kwargs):

        try:
            wizard_id = int(wizard_id)
        except (TypeError, ValueError):
            return request.not_found()

        wizard = request.env[
            'purchase.detail.report'
        ].browse(wizard_id).exists()

        if not wizard:
            return request.not_found()

        if wizard.create_uid != request.env.user:
            return request.not_found()

        report_lines = wizard.get_data()

        return request.render(
            'custom_report_xlsx.purchase_detail_report_preview',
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
        '/download/excel',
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

        if model != 'purchase.detail.report':
            return request.not_found()

        wizard = request.env[
            'purchase.detail.report'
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
                        report_name or 'Purchase Detail Report'
                    ),
                ),
            ],
        )

        # Generate XLSX into response
        wizard.get_xlsx(response)

        return response