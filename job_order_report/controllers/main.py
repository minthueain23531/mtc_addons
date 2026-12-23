import io
import xlsxwriter
from odoo import http
from odoo.http import request, content_disposition


class JobOrderReportExcel(http.Controller):

    @http.route(['/report/excel/job_order'], type='http', auth='user')
    def get_job_order_excel(self, date_from=None, date_to=None, company_id=None, **kwargs):
        if not date_from or not date_to:
            return request.not_found()

        date_from_str = date_from
        date_to_str = date_to

        # SQL Query
        query = """
            SELECT 
                mrp.name AS job_order_no,
                pt.name->>'en_US' AS product,
                mrp.product_qty AS qty,
                TO_CHAR(mrp.date_start, 'YYYY-MM-DD') AS start_date,
                TO_CHAR(mrp.date_finished, 'YYYY-MM-DD') AS end_date,
                CASE 
                    WHEN mrp.state = 'done' THEN 'Finished'
                    WHEN mrp.state IN ('confirmed', 'planned', 'progress') THEN 'Ongoing'
                    ELSE 'Other'
                END AS status
            FROM 
                mrp_production mrp
            INNER JOIN product_product AS pp ON pp.id = mrp.product_id
            INNER JOIN product_template AS pt ON pt.id = pp.product_tmpl_id
            WHERE mrp.state NOT IN ('draft', 'cancel')
              AND TO_CHAR(mrp.date_start, 'YYYY-MM-DD') BETWEEN %s AND %s
        """

        params = [date_from_str, date_to_str]

        if company_id:
            query += " AND mrp.company_id = %s"
            params.append(company_id)

        request.env.cr.execute(query, params)
        records = request.env.cr.dictfetchall()

        if not records:
            return request.make_response('No data found.', [('Content-Type', 'text/plain')])

        # Create in-memory Excel file
        excel = io.BytesIO()
        workbook = xlsxwriter.Workbook(excel, {'in_memory': True})
        sheet = workbook.add_worksheet('Job Order Report')

        # Styles
        title_style = workbook.add_format({
            'font_name': 'Arial', 'font_size': 16,
            'valign': 'vcenter', 'align': 'center', 'bold': True,
            'bg_color': '#d3d3d3',
        })

        header_style = workbook.add_format({
            'font_name': 'Arial', 'font_size': 10, 'bold': True,
            'valign': 'vcenter', 'align': 'center', 'border': 1,
        })

        cell_style = workbook.add_format({
            'font_name': 'Arial', 'font_size': 9,
            'valign': 'vcenter', 'align': 'left', 'border': 1,
        })

        serial_style = workbook.add_format({
            'font_name': 'Arial', 'font_size': 9,
            'valign': 'vcenter', 'align': 'center', 'border': 1,
        })

        number_style = workbook.add_format({
            'font_name': 'Arial', 'font_size': 9,
            'valign': 'vcenter', 'align': 'right', 'border': 1,
            'num_format': '#,##0.00'
        })

        total_style = workbook.add_format({
            'font_name': 'Arial', 'font_size': 10, 'bold': True,
            'valign': 'vcenter', 'align': 'right', 'border': 1,
            'bg_color': '#FFFFCC'
        })

        # Title
        sheet.merge_range('A1:H1', 'EXCELLENT OFFICE AUTOMATION COMPANY LIMITED', title_style)
        sheet.merge_range('A2:H2', 'Job Order Report', title_style)

        # Date Filters
        sheet.write('A4', 'From', header_style)
        sheet.write('B4', date_from_str or '', cell_style)
        sheet.write('A5', 'To', header_style)
        sheet.write('B5', date_to_str or '', cell_style)

        # Column Headers
        headers = ['Sr.No', 'Job Order No', 'Product', 'Order (Qty;)', 'Start Date',
                   'Finished Date', 'Status', 'Remark']

        row = 5
        for col, header in enumerate(headers):
            sheet.write(row, col, header, header_style)

        # Write Data Rows
        total_qty = 0
        for idx, record in enumerate(records, start=1):
            row += 1
            qty = record.get('qty') or 0
            total_qty += qty
            sheet.write(row, 0, idx, serial_style)
            sheet.write(row, 1, record.get('job_order_no'), cell_style)
            sheet.write(row, 2, record.get('product'), cell_style)
            sheet.write_number(row, 3, qty, number_style)
            sheet.write(row, 4, record.get('start_date'), cell_style)
            sheet.write(row, 5, record.get('end_date'), cell_style)
            sheet.write(row, 6, record.get('status'), cell_style)
            sheet.write(row, 7, '', cell_style)  # Empty remark field

        # Totals Row
        # row += 1
        # sheet.write(row, 2, 'Total', total_style)
        # sheet.write_number(row, 3, total_qty, total_style)

        # Set column widths
        column_widths = [6, 18, 25, 15, 15, 15, 15, 20]
        for i, width in enumerate(column_widths):
            sheet.set_column(i, i, width)

        workbook.close()
        excel.seek(0)

        filename = 'Job_Order_Report.xlsx'
        headers = [
            ('Content-Type', 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'),
            ('Content-Disposition', content_disposition(filename)),
        ]
        return request.make_response(excel.read(), headers)
