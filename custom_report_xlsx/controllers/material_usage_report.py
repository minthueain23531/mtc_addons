from odoo import http
from odoo.http import request


class MaterialUsageReportController(http.Controller):

    @http.route(
        '/material_usage_report/preview',
        type='http',
        auth='user',
        methods=['GET'],
    )
    def material_usage_report_preview(self, wizard_id=None, **kwargs):
        if not wizard_id:
            return request.not_found()

        try:
            wizard_id = int(wizard_id)
        except (TypeError, ValueError):
            return request.not_found()

        wizard = request.env[
            'material.usage.report'
        ].browse(wizard_id).exists()

        if not wizard:
            return request.not_found()

        records = wizard.get_data()

        return request.render(
            'custom_report_xlsx.material_usage_report_preview',
            {
                'wizard': wizard,
                'records': records,
                'report_count': len(records),
            },
        )

    @http.route(
        '/material_usage_report/download/excel',
        type='http',
        auth='user',
        methods=['GET'],
    )
    def download_material_usage_excel(self, wizard_id=None, **kwargs):
        if not wizard_id:
            return request.not_found()

        try:
            wizard_id = int(wizard_id)
        except (TypeError, ValueError):
            return request.not_found()

        wizard = request.env[
            'material.usage.report'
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
                    'attachment; filename="Material_Usage_Report.xlsx"',
                ),
            ],
        )

        wizard.get_xlsx(response)
        return response