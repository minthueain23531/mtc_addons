from odoo import http
from odoo.http import request


class DailyStockHistoryReportController(http.Controller):

    @http.route(
        '/daily_stock_history_report_wizard/preview',
        type='http',
        auth='user',
        methods=['GET'],
    )
    def daily_stock_history_report_preview(
        self,
        wizard_id=None,
        **kwargs
    ):

        if not wizard_id:
            return request.not_found()

        wizard = request.env[
            'daily.stock.history.report.wizard'
        ].browse(
            int(wizard_id)
        ).exists()

        if not wizard:
            return request.not_found()

        report_data = wizard._prepare_report_data()

        return request.render(
            'daily_stock_history_report.daily_stock_history_report_preview',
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
        '/daily_stock_history_report_wizard/download/excel',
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
            'daily.stock.history.report.wizard'
        ].browse(wizard_id).exists()

        if not wizard:
            return request.not_found()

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
                    'attachment; filename="Daily_Stock_History_Report.xlsx"',
                ),
            ],
        )

        wizard.get_xlsx(response)

        return response