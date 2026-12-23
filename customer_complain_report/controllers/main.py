import io
import xlsxwriter
from odoo import http
from odoo.http import request, content_disposition
from datetime import datetime


class CustomerComplainReportExcel(http.Controller):

    @http.route(['/report/excel/customer_complain'], type='http', auth='user')
    def get_customer_complain_excel(self, date_from=None, date_to=None, company_id=None, **kwargs):
        if not date_from or not date_to:
            return request.not_found()

        # Convert to string-safe params
        date_from_str = date_from
        date_to_str = date_to

        query = f"""
            SELECT 
                cc.name AS complain_no,
                cc.number_of_complain AS no_of_complain,
                so.name AS job_order,
                TO_CHAR(cc.inspection_date, 'YYYY-MM-DD') as inspection_date,
                TO_CHAR(cc.delivery_date, 'YYYY-MM-DD') as delivery_date,
                TO_CHAR(cc.complain_date, 'YYYY-MM-DD') as complain_date,
                TO_CHAR(cc.target_date, 'YYYY-MM-DD') as target_date,
                TO_CHAR(cc.complete_date, 'YYYY-MM-DD') as complete_date,
                cc.description,
                rp.name AS customer,
                rc.name AS root_cause,
                cs.name AS solution,
                cms.name->>'en_US' as action,
                cc.remark
            FROM customer_complaint cc
            LEFT JOIN sale_order so ON so.id = cc.sale_order_id
            LEFT JOIN root_cause rc ON rc.id = cc.root_cause_id
            LEFT JOIN complaint_solution cs ON cs.id = cc.solution_id
            LEFT JOIN complaint_stage cms ON cms.id = cc.complaint_stage_id
            LEFT JOIN res_partner rp ON rp.id = cc.partner_id
            WHERE TO_CHAR(cc.complain_date, 'YYYY-MM-DD') BETWEEN %s AND %s
        """
        params = [date_from_str, date_to_str]
        if company_id:
            query += " AND cc.company_id = %s"
            params.append(company_id)

        request.env.cr.execute(query, params)
        records = request.env.cr.dictfetchall()

        if not records:
            return request.make_response('No data found.', [('Content-Type', 'text/plain')])

        # Create in-memory file
        excel = io.BytesIO()
        workbook = xlsxwriter.Workbook(excel, {'in_memory': True})
        sheet = workbook.add_worksheet('Customer Complaint Report')

        # Define formats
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

        # Write title
        sheet.merge_range('A1:H1', 'EXCELLENT OFFICE AUTOMATION COMPANY LIMITED', title_style)
        sheet.merge_range('A2:H2', 'Customer Complaint Report', title_style)

        # Write filter range
        sheet.write('A4', 'From', header_style)
        sheet.write('B4', date_from_str or '', cell_style)
        sheet.write('A5', 'To', header_style)
        sheet.write('B5', date_to_str or '', cell_style)

        # Write headers
        headers = ['Sr.No', 'Items', 'Total No. of Complain', 'Job Order No', 'Inspection Date',
                   'Delivery Date', 'Complain Date', 'Target Date', 'Complete Date', 'Description',
                   'Customer Name', 'Root-Cause', 'Solution', 'Action', 'Remark']

        row = 5
        for col, header in enumerate(headers):
            sheet.write(row, col, header, header_style)

        # Write data
        for idx, record in enumerate(records, start=1):
            row += 1
            sheet.write(row, 0, idx, serial_style)
            sheet.write(row, 1, record.get('complain_no'), cell_style)
            sheet.write(row, 2, record.get('no_of_complain'), cell_style)
            sheet.write(row, 3, record.get('job_order'), cell_style)
            sheet.write(row, 4, record.get('inspection_date'), cell_style)
            sheet.write(row, 5, record.get('delivery_date'), cell_style)
            sheet.write(row, 6, record.get('complain_date'), cell_style)
            sheet.write(row, 7, record.get('target_date'), cell_style)
            sheet.write(row, 8, record.get('complete_date'), cell_style)
            sheet.write(row, 9, record.get('description'), cell_style)
            sheet.write(row, 10, record.get('customer'), cell_style)
            sheet.write(row, 11, record.get('root_cause'), cell_style)
            sheet.write(row, 12, record.get('solution'), cell_style)
            sheet.write(row, 13, record.get('action'), cell_style)
            sheet.write(row, 14, record.get('remark'), cell_style)

        # Set column widths
        sheet.set_column(0, 0, 6)   # Sr.No
        sheet.set_column(1, 14, 20) # All others

        workbook.close()
        excel.seek(0)

        filename = 'Customer_Complaint_Report.xlsx'
        headers = [
            ('Content-Type', 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'),
            ('Content-Disposition', content_disposition(filename)),
        ]
        return request.make_response(excel.read(), headers)
