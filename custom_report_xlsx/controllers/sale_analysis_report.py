from odoo import http
from odoo.http import request


class SaleAnalysisReportController(http.Controller):

    @http.route(
        '/sale_analysis_report/preview',
        type='http',
        auth='user',
        methods=['GET'],
    )
    def sale_analysis_preview(self, wizard_id, **kwargs):

        try:
            wizard_id = int(wizard_id)
        except (TypeError, ValueError):
            return request.not_found()

        wizard = request.env[
            'wizard.sale.analysis.report'
        ].browse(wizard_id).exists()

        if not wizard:
            return request.not_found()

        if wizard.create_uid != request.env.user:
            return request.not_found()

        report_data = wizard._prepare_report_data()

        return request.render(
            'custom_report_xlsx.sale_analysis_report_preview',
            {
                'wizard': wizard,
                'report_lines': report_data['lines'],
                'grand_total': report_data['grand_total'],
                'report_count': report_data['count'],
            }
        )

    # ============================================================
    # XLSX DOWNLOAD
    # ============================================================

    @http.route(
        '/sale_analysis_report/download',
        type='http',
        auth='user',
        methods=['GET'],
    )
    def sale_analysis_download(self, wizard_id, **kwargs):

        try:
            wizard_id = int(wizard_id)
        except (TypeError, ValueError):
            return request.not_found()

        wizard = request.env[
            'wizard.sale.analysis.report'
        ].browse(wizard_id).exists()

        if not wizard:
            return request.not_found()

        if wizard.create_uid != request.env.user:
            return request.not_found()

        response = request.make_response(
            None,
            headers=[
                (
                    'Content-Type',
                    'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
                ),
                (
                    'Content-Disposition',
                    'attachment; filename="Sale Analysis Detail Report.xlsx"',
                ),
            ],
        )

        # get_xlsx() expects an Odoo HTTP response
        wizard.get_xlsx(response)

        return response