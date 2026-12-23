from odoo import http
from odoo.http import request


class SaleOrderBalanceReportController(http.Controller):

    @http.route(
        '/sale_order_balance_report/preview',
        type='http',
        auth='user',
        methods=['GET'],
    )
    def sale_order_balance_report_preview(
        self,
        wizard_id=None,
        **kwargs
    ):

        if not wizard_id:
            return request.not_found()

        wizard = request.env[
            'sale.balance.report'
        ].browse(
            int(wizard_id)
        ).exists()

        if not wizard:
            return request.not_found()

        report_data = wizard._prepare_report_data()

        return request.render(
            'custom_report_xlsx.sale_order_balance_report_preview',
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
        '/sale_order_balance_report/download/excel',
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
            'sale.balance.report'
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
                    'attachment; filename="Sale_Order_Balance_Report.xlsx"',
                ),
            ],
        )

        wizard.get_xlsx(response)
        return response