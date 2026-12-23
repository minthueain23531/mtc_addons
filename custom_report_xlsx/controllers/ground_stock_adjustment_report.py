from odoo import http
from odoo.http import request


class GroundStockAdjustmentReportController(http.Controller):

    def _get_wizard(self, wizard_id):
        try:
            wizard_id = int(wizard_id)
        except (TypeError, ValueError):
            return request.env['ground.stock.adj.report']

        wizard = request.env[
            'ground.stock.adj.report'
        ].browse(wizard_id).exists()
        if not wizard or wizard.create_uid != request.env.user:
            return request.env['ground.stock.adj.report']
        return wizard

    @http.route(
        '/ground_stock_adj_report/preview',
        type='http',
        auth='user',
        methods=['GET'],
    )
    def preview(self, wizard_id=None, **kwargs):
        wizard = self._get_wizard(wizard_id)
        if not wizard:
            return request.not_found()

        records = wizard.get_data()
        return request.render(
            'custom_report_xlsx.ground_stock_adjustment_report_preview',
            {
                'wizard': wizard,
                'records': records,
                'report_count': len(records),
            },
        )

    @http.route(
        '/ground_stock_adj_report/download/excel',
        type='http',
        auth='user',
        methods=['GET'],
    )
    def download_excel(self, id=None, **kwargs):
        wizard = self._get_wizard(id)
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
                    'attachment; filename="Ground_Stock_Adjustment_Report.xlsx"',
                ),
            ],
        )
        wizard.get_xlsx(response)
        return response
