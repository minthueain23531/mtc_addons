from odoo import http
from odoo.http import request


class SaleDetailReportController(http.Controller):

    @http.route(
        '/sale_detail_report/preview',
        type='http',
        auth='user',
        methods=['GET'],
    )
    def sale_detail_preview(self, wizard_id, **kwargs):

        try:
            wizard_id = int(wizard_id)
        except (TypeError, ValueError):
            return request.not_found()

        wizard = request.env[
            'sale.detail.report'
        ].browse(wizard_id).exists()

        if not wizard:
            return request.not_found()

        # --------------------------------------------------------
        # Security:
        # Only allow the user who created the wizard to preview it.
        # --------------------------------------------------------

        if wizard.create_uid != request.env.user:
            return request.not_found()

        # --------------------------------------------------------
        # Prepare data ONCE
        # --------------------------------------------------------

        report_data = wizard._prepare_report_data()

        return request.render(
            'custom_report_xlsx.sale_detail_report_preview',
            {
                'wizard': wizard,
                'report_lines': report_data.get('lines', []),
                'report_count': report_data.get('count', 0),
            }
        )

    # ============================================================
    # XLSX Download
    # ============================================================

    @http.route(
        '/sale_detail_report/download/excel',
        type='http',
        auth='user',
        methods=['GET'],
    )
    def download_excel(self, id=None, **kwargs):

        if not id:
            return request.not_found()

        try:
            wizard_id = int(id)
        except (TypeError, ValueError):
            return request.not_found()

        wizard = request.env[
            'sale.detail.report'
        ].browse(wizard_id).exists()

        if not wizard:
            return request.not_found()

        # Security
        if wizard.create_uid != request.env.user:
            return request.not_found()

        response = request.make_response(
            b'',
            headers=[
                (
                    'Content-Type',
                    'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
                ),
                (
                    'Content-Disposition',
                    'attachment; filename="Sale_Detail_Report.xlsx"',
                ),
            ],
        )

        wizard.get_xlsx(response)

        return response