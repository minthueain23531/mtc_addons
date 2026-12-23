from odoo import http
from odoo.http import request


class SaleOrderReportController(http.Controller):

    @http.route(
        '/sale_registry_report_invoice/preview',
        type='http',
        auth='user',
        methods=['GET'],
    )
    def sale_registry_report_invoice_preview(
        self,
        wizard_id=None,
        **kwargs
    ):

        if not wizard_id:
            return request.not_found()

        wizard = request.env[
            'sale.registry.report.invoice'
        ].browse(
            int(wizard_id)
        ).exists()

        if not wizard:
            return request.not_found()

        report_data = wizard._prepare_report_data()

        return request.render(
            'custom_report_xlsx.sale_registry_report_invoice_preview',
            {
                'wizard': wizard,
                'report_lines': report_data.get('report_lines', []),
                'report_count': report_data.get('report_count', 0),
                'totals': report_data.get('totals', {}),
                'totals_display': report_data.get('totals_display', {}),
            }
        )
    # ============================================================
    # XLSX Download
    # ============================================================

    @http.route(
        '/sale_registry_report_invoice/download/excel',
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
            'sale.registry.report.invoice'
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
                    'attachment; filename="Sale_Registry_Report_Invoice.xlsx"',
                ),
            ],
        )

        wizard.get_xlsx(response)
        return response
