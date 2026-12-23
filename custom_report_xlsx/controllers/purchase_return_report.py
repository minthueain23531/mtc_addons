from odoo import http
from odoo.http import request


class PurchaseReturnReportController(http.Controller):

    @http.route(
        '/purchase_return_report/download/excel',
        type='http',
        auth='user',
        methods=['GET'],
    )
    def download_xlsx(self, wizard_id=None, **kwargs):
        try:
            wizard_id = int(wizard_id)
        except (TypeError, ValueError):
            return request.not_found()

        wizard = request.env[
            'purchase.return.report'
        ].browse(wizard_id).exists()

        if not wizard or wizard.create_uid != request.env.user:
            return request.not_found()

        response = request.make_response(
            b'',
            headers=[
                (
                    'Content-Type',
                    'application/vnd.openxmlformats-officedocument.'
                    'spreadsheetml.sheet',
                ),
                (
                    'Content-Disposition',
                    'attachment; filename="Purchase_Return_Report.xlsx"',
                ),
            ],
        )
        wizard.get_xlsx(response)
        return response

    @http.route(
        '/purchase_return_report/preview',
        type='http',
        auth='user',
        methods=['GET'],
    )
    def purchase_return_preview(self, wizard_id=None, **kwargs):
        try:
            wizard_id = int(wizard_id)
        except (TypeError, ValueError):
            return request.not_found()

        wizard = request.env[
            'purchase.return.report'
        ].browse(wizard_id).exists()

        if not wizard or wizard.create_uid != request.env.user:
            return request.not_found()

        report_lines = wizard.get_data()
        return request.render(
            'custom_report_xlsx.purchase_return_report_preview',
            {
                'wizard': wizard,
                'report_lines': report_lines,
                'report_count': len(report_lines),
                'line_count': sum(
                    line.get('product_line_count', 1)
                    for line in report_lines
                ),
            },
        )
