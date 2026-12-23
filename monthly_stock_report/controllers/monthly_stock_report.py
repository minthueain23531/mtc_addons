from odoo import http
from odoo.http import content_disposition, request


class MonthlyStockReportController(http.Controller):

    @http.route('/monthly_stock_report/<int:wizard_id>/preview',
                type='http', auth='user', methods=['GET'])
    def preview(self, wizard_id):
        wizard = request.env['monthly.stock.report.wizard'].browse(wizard_id).exists()
        if not wizard:
            return request.not_found()
        return request.render('monthly_stock_report.report_preview', wizard._get_report())

    @http.route('/monthly_stock_report/<int:wizard_id>/xlsx',
                type='http', auth='user', methods=['GET'])
    def download(self, wizard_id):
        wizard = request.env['monthly.stock.report.wizard'].browse(wizard_id).exists()
        if not wizard:
            return request.not_found()
        report = wizard._get_report()
        filename = f"Monthly_Stock_Report_{report['from_date']:%Y-%m}.xlsx"
        return request.make_response(wizard._xlsx(report), headers=[
            ('Content-Type', 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'),
            ('Content-Disposition', content_disposition(filename)),
            ('Cache-Control', 'no-store'),
        ])
