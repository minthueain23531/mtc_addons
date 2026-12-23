# -*- coding: utf-8 -*-
from io import BytesIO
import xlsxwriter

from odoo import http
from odoo import models, fields, api, _
from odoo.http import request, content_disposition
from odoo.exceptions import UserError


class SalesTargetReportController(http.Controller):
    """Controller to handle report generation and download."""

    @http.route('/download/excel2', type='http', auth='user')
    def download_excel(self, id, model, report_name, **kwargs):
        """Download the Excel report."""
        wizard = request.env[model].browse(int(id))
        response = request.make_response(None, headers=[
            ('Content-Type', 'application/vnd.ms-excel'),
            ('Content-Disposition', content_disposition(f'{report_name}.xlsx'))
        ])
        self.generate_xlsx_report(wizard, response)
        return response

    def generate_xlsx_report(self, wizard, response):
        """Generate the XLSX report with dynamic time periods."""
        # Fetch data
        data_fetch = request.env['sale.target.data.fetch']
        records = data_fetch.get_data(
            wizard.company_id, wizard.from_date, wizard.to_date,
            wizard.sale_team_id, wizard.salesperson_id, wizard.product_ids, wizard.category_id
        )

        if not records:
            raise UserError(_('No data found to generate the report.'))

        # Calculate dynamic time periods
        time_periods = data_fetch.get_time_periods(wizard.from_date, wizard.to_date)

        # Create Excel file
        output = BytesIO()
        workbook = xlsxwriter.Workbook(output, {'in_memory': True})
        sheet = workbook.add_worksheet()

        # Formatting styles
        title_style = workbook.add_format({
            'font_name': 'Arial', 'font_size': 15,
            'valign': 'vcenter', 'align': 'center', 'bold': True,
            'bg_color': '#d3d3d3',
        })
        header_style = workbook.add_format({'bold': True, 'bg_color': '#D3D3D3'})
        content_style = workbook.add_format({'align': 'center'})
        number_style = workbook.add_format({'align': 'right', 'num_format': '#,##0.00'})

        # Write title
        sheet.merge_range(0, 0, 0, 6 + len(time_periods) * 2, 'Sales Target Report Vs Actual', title_style)

        # Write headers
        sheet.write(2, 0, ('No.'), header_style)
        sheet.write(2, 1, ('Sales Person'), header_style)
        sheet.write(2, 2, ('Sales Team'), header_style)
        sheet.write(2, 3, ('Product Name'), header_style)
        sheet.write(2, 4, ('Product Category'), header_style)

        # Write time period headers
        col = 5
        for period_name, _, _ in time_periods:
            sheet.write(2, col, f'{period_name} Target Amount', header_style)
            sheet.write(2, col + 1, f'{period_name} Sales Amount', header_style)
            col += 2

        # Write data rows
        for idx, record in enumerate(records, start=3):
            sheet.write(idx, 0, idx - 2, content_style)  # Row number
            sheet.write(idx, 1, record['salespersons'], content_style)  # Salespersons
            sheet.write(idx, 2, record['sale_teams'], content_style)  # Sale Teams
            sheet.write(idx, 3, record['product_name'], content_style)
            sheet.write(idx, 4, record['category_name'], content_style)

            # Write target and sales amounts for each time period
            col = 5
            for period_name, _, _ in time_periods:
                period_data = record['periods'].get(period_name, {})
                target_amount = period_data.get('target_amount', 0.0)
                sales_amount = period_data.get('sales_amount', 0.0)

                sheet.write(idx, col, target_amount, number_style)
                sheet.write(idx, col + 1, sales_amount, number_style)
                col += 2

        # Adjust column widths
        sheet.set_column(0, 2, 18)
        sheet.set_column(3, 4, 22)
        for col in range(5, 5 + len(time_periods) * 2):
            sheet.set_column(col, col, 22)

        # Close workbook and write to response
        workbook.close()
        output.seek(0)
        response.stream.write(output.read())
        output.close()
