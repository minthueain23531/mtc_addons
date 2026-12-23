
from odoo import http
from odoo.http import request


class DeliveryOrderBalanceReportController(http.Controller):

    # ---------------------------------------------------------
    # Preview
    # ---------------------------------------------------------
    @http.route(
        '/delivery_order_report/preview',
        type='http',
        auth='user',
        methods=['GET'],
    )
    def delivery_order_report_preview(self, wizard_id=None, **kwargs):

        if not wizard_id:
            return request.not_found()

        try:
            wizard_id = int(wizard_id)
        except (TypeError, ValueError):
            return request.not_found()

        wizard = request.env[
            'delivery.order.report'
        ].browse(wizard_id).exists()

        if not wizard:
            return request.not_found()

        # Fetch the SQL result only once.
        records = wizard.get_data()

        return request.render(
            'custom_report_xlsx.delivery_order_report_preview',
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
        '/delivery_order_report/download/excel',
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
            'delivery.order.report'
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
                    'attachment; filename="Delivery_Order_Report.xlsx"',
                ),
            ],
        )

        wizard.get_xlsx(response)

        return response
