from odoo import http
from odoo.http import request


class InventoryMultiUomReportController(http.Controller):

    @http.route(
        '/inventory_multi_uom_report_wizard/preview',
        type='http',
        auth='user',
        methods=['GET'],
    )
    def inventory_multi_uom_report_preview(
        self,
        wizard_id=None,
        **kwargs
    ):

        # -----------------------------------------------------
        # CHECK WIZARD ID
        # -----------------------------------------------------

        if not wizard_id:
            return request.not_found()

        try:
            wizard_id = int(wizard_id)
        except (TypeError, ValueError):
            return request.not_found()

        # -----------------------------------------------------
        # GET WIZARD
        # IMPORTANT:
        # actual model is multi_uom.report.wizard
        # -----------------------------------------------------

        wizard = request.env[
            'multi_uom.report.wizard'
        ].browse(
            wizard_id
        ).exists()

        if not wizard:
            return request.not_found()

        # -----------------------------------------------------
        # PREPARE DATA
        # -----------------------------------------------------

        report_data = wizard._prepare_report_data()

        # -----------------------------------------------------
        # RENDER QWEB
        # -----------------------------------------------------

        return request.render(
            'inventory_multi_uom_report.report_inventory_multi_uom_report_preview',
            {
                'wizard': wizard,

                'report_lines':
                    report_data.get(
                        'lines',
                        []
                    ),

                'report_count':
                    report_data.get(
                        'count',
                        0
                    ),
            }
        )
    # ============================================================
    # XLSX Download
    # ============================================================

    @http.route(
        '/multi_uom_report_wizard/download/excel',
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
            'multi_uom.report.wizard'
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
                    'attachment; filename="Inventory_Multi_Uom_Report.xlsx"',
                ),
            ],
        )

        wizard.get_xlsx(response)

        return response