
from odoo import http
from odoo.http import request


class GoodReceiptReportController(http.Controller):

    # ---------------------------------------------------------
    # Preview
    # ---------------------------------------------------------
    @http.route(
        '/good_receipt_report/preview',
        type='http',
        auth='user',
        methods=['GET'],
    )
    def good_receipt_report_preview(self, wizard_id=None, **kwargs):

        if not wizard_id:
            return request.not_found()

        try:
            wizard_id = int(wizard_id)
        except (TypeError, ValueError):
            return request.not_found()

        wizard = request.env[
            'good.receipt.report'
        ].browse(wizard_id).exists()

        if not wizard:
            return request.not_found()

        # Fetch the SQL result only once.
        records = wizard.get_data()

        return request.render(
            'custom_report_xlsx.good_receipt_report_preview',
            {
                'wizard': wizard,
                'records': records,
                'report_count': len(records),
            },
        )
    # ---------------------------------------------------------
    # XLSX Download
    # ---------------------------------------------------------
    @http.route(
        '/good_receipt_report/download/excel',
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
            'good.receipt.report'
        ].browse(wizard_id).exists()

        if not wizard:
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
                    'attachment; filename="Goods_Receipt_Report.xlsx"',
                ),
            ],
        )

        wizard.get_xlsx(response)

        return response
