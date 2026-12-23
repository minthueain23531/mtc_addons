from io import BytesIO
import xlsxwriter
from odoo import http
from odoo import models, fields, api, _
from odoo.http import request, content_disposition
from odoo.exceptions import UserError


class PlanSaleReportController(http.Controller):
    """Controller to handle report generation and download."""

    @http.route('/download/excel', type='http', auth='user')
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
        data_fetch = request.env['plan.sale.report.data.fetch']
        records = data_fetch.get_data(
            wizard.year_from_id, wizard.year_to_id, wizard.month_from, wizard.month_to,wizard.product_ids
        )

        if not records:
            raise UserError(_('No data found to generate the report.'))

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
        header_style = workbook.add_format({'bold': True, 'bg_color': '#D3D3D3','align': 'center', 'border': 1})
        content_style = workbook.add_format({'bold': True, 'bg_color': '#1fd655','align': 'center', 'border': 1})
        number_style = workbook.add_format({'align': 'right', 'num_format': '#,##0.00', 'border': 1})
        column_style = workbook.add_format({'bold': True, 'align': 'center', 'bg_color': '#FFFFFF', 'border': 1})
        column_style_without_border = workbook.add_format({'bold': True, 'align': 'center'})
        record = records[0]
        col = 0
        row = 0
        month_col = 0

        # for overall total count of plan, sale and mo
        month_count = len(record['month'])
        totals = [{'plan_qty': 0, 'sale_count': 0, 'mo_count': 0} for _ in range(month_count)]

        # Date range
        concat_range = record['date_range'][0].strftime('%Y') + '-' + record['date_range'][1].strftime('%Y') + ' Forecast'
        sheet.write(1, 0, concat_range,column_style)

        # First column for Product name
        sheet.write(row, col, 'Product', column_style)
        col += 1
        month_col += 1

        # Columns for each month
        for rec in record['month']:
            sheet.write(row,col, 'Plan', header_style)
            col += 1
            sheet.write(row, col, 'Actual Sale Order', content_style)
            col += 1
            sheet.write(row, col, 'Actual Production', header_style)
            col += 1
            sheet.merge_range(1,month_col,1,month_col+2, rec, column_style)
            month_col += 3
        row += 2
        col = 0
        col_difference = 3
        for line in record['line']:
            sheet.write(row,col, line['product'], column_style_without_border)
            for plan in line['plans']:
                plan_month = plan['plan_month']
                month_index = record['month'].index(plan_month)
                totals[month_index]['plan_qty'] += plan['plan_qty']
                totals[month_index]['sale_count'] += plan['sale_count']
                totals[month_index]['mo_count'] += plan['mo_count']
                col_index = (col_difference * month_index) + 1
                sheet.write(row, col_index, plan['plan_qty'] or '0', column_style_without_border)
                sheet.write(row, col_index + 1, plan['sale_count'] or '0', column_style_without_border)
                sheet.write(row, col_index + 2, plan['mo_count'] or '0', column_style_without_border)
            row += 1

        # Write totals to the sheet
        total_row = row
        total_column = 0
        sheet.write(total_row, total_column, 'Total Ton', column_style_without_border)

        for i, total in enumerate(totals):
            col_index = (col_difference * i) + 1

            def write_if_not_zero(value, col_offset):
                if value != 0:
                    sheet.write(total_row, col_index + col_offset, value, column_style_without_border)
                else:
                    sheet.write(total_row, col_index + col_offset, '', column_style_without_border)

            write_if_not_zero(total['plan_qty'], 0)
            write_if_not_zero(total['sale_count'], 1)
            write_if_not_zero(total['mo_count'], 2)


        # Adjust column widths and height
        sheet.set_column(0, 100, 20)
        for row in range(30):
            sheet.set_row(row, 30)

        # Close workbook and write to response
        workbook.close()
        output.seek(0)
        response.stream.write(output.read())
        output.close()