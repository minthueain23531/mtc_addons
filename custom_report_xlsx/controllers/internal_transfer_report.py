from odoo import http
from odoo.http import request


class InternalTransferReportController(http.Controller):

    @http.route(
        '/internal_transfer_report/preview',
        type='http',
        auth='user',
        methods=['GET'],
    )
    def internal_transfer_report_preview(self, wizard_id=None, **kwargs):
        if not wizard_id:
            return request.not_found()

        try:
            wizard_id = int(wizard_id)
        except (TypeError, ValueError):
            return request.not_found()

        wizard = request.env[
            'internal.transfer.report'
        ].browse(wizard_id).exists()

        if not wizard:
            return request.not_found()

        records = wizard.get_data()

        return request.render(
            'custom_report_xlsx.internal_transfer_report_preview',
            {
                'wizard': wizard,
                'records': records,
                'report_count': len(records),
            },
        )

    @http.route(
        '/internal_transfer_report/download/excel',
        type='http',
        auth='user',
        methods=['GET'],
    )
    def download_internal_transfer_excel(self, wizard_id=None, **kwargs):
        if not wizard_id:
            return request.not_found()

        try:
            wizard_id = int(wizard_id)
        except (TypeError, ValueError):
            return request.not_found()

        wizard = request.env[
            'internal.transfer.report'
        ].browse(wizard_id).exists()

        if not wizard:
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
                    'attachment; filename="Internal_Transfer_Report.xlsx"',
                ),
            ],
        )

        wizard.get_xlsx(response)
        return response