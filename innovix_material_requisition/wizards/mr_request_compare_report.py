import xlsxwriter
from odoo import api, models, fields, _
from odoo.exceptions import UserError
from io import BytesIO


class MRRequestCompareReport(models.TransientModel):
    _name = 'mr.request.compare.report'
    _description = 'MR Request Compare Report'

    def _company_id_domain(self):
        return [('id', 'in', self.env.user.company_ids.ids)]

    company_id = fields.Many2one('res.company', 'Company', domain=_company_id_domain,
                                 default=lambda self: self.env.user.company_id.id)
    date_from = fields.Date(string="Date From")
    date_to = fields.Date(string="Date To")

    def action_preview(self):
        self.ensure_one()
        self.get_data()
        return {
            'type': 'ir.actions.act_url',
            'url': '/mr_request_compare_report/preview?wizard_id=%s' % self.id,
            'target': 'new',
        }

    def print_report(self):
        report_name = 'MR Request Compare Report'
        records = self.get_data()
        return {
            'type': 'ir.actions.act_url',
            'url': '/mr_request_compare_report/download/excel?id=%s&model=%s&report_name=%s' % (
                self.id, self._name, report_name
            ),
            'target': 'new',
        }

    def get_data(self):
        condition_str = " "
        # import pdb
        # pdb.set_trace()
        if self.company_id:
            condition_str += " and mr.company_id = " + str(self.company_id.id)

        if self.date_from and self.date_to:
            condition_str += " and DATE(mr.create_date) between '%s' and '%s'" % (
                self.date_from, self.date_to
            )

        self.env.cr.execute("""          
                    SELECT 
                    mr.name AS mr_no,
                    mri.product_code AS material_code,
                    pt.name ->> 'en_US' AS product_name,
                    ot.name AS order_type,
                    he.name AS employee_name,
                    hd.name ->> 'en_US' AS department_name,
                    rp.name AS created_person,
                    mri.product_uom_qty AS request_qty,
                    mri.on_hand_qty AS on_hand_qty,
                    mri.done_qty AS done_qty,
                     (
                        SELECT COALESCE(SUM(mri2.product_uom_qty), 0) - COALESCE(SUM(mri2.done_qty), 0)
                        FROM material_requisition_items mri2
                        INNER JOIN material_requisition mr2 ON mr2.id = mri2.request_id
                        WHERE mri2.product_id = mri.product_id
                          AND mr2.id <> mr.id
                     ) AS reserve_qty,
                    TO_CHAR(mr.required_date , 'dd/MM/YYYY') AS required_date,
                    TO_CHAR(mr.schedule_date , 'dd/MM/YYYY') AS document_date,
                    mr.picking_state AS picking_status,
                    mr.state AS approval_status
                
                FROM 
                    material_requisition AS mr
                INNER JOIN material_requisition_items AS mri 
                    ON mri.request_id = mr.id
                INNER JOIN product_product AS pp 
                    ON pp.id = mri.product_id
                INNER JOIN product_template AS pt
                    ON pt.id = pp.product_tmpl_id 
                INNER JOIN order_type AS ot 
                    ON ot.id= mr.order_type
                LEFT JOIN hr_employee AS he
                    ON he.id=mr.employee_id
                LEFT JOIN hr_department AS hd
                    ON hd.id = he.department_id
                LEFT JOIN res_users AS ru 
                    ON ru.id = mr.create_uid
                LEFT JOIN res_partner AS rp 
                    ON rp.id = ru.partner_id
                WHERE mr.state in ('final_approve')

                """ + condition_str + """ order by mr.create_date """)
        records = self.env.cr.dictfetchall()
        if not records:
            raise UserError(_('There is no data.'))
        return records

    def get_xlsx(self, response):
        records = self.get_data()
        excel = BytesIO()
        workbook = xlsxwriter.Workbook(excel, {'in_memory': True})
        sheet = workbook.add_worksheet('Sheet1')

        title_style = workbook.add_format({
            'font_name': 'Arial', 'font_size': 16,
            'valign': 'vcenter', 'align': 'center', 'bold': True,
            'bg_color': '#d3d3d3',
        })

        header_style = workbook.add_format({
            'font_name': 'Arial', 'font_size': 10, 'bold': True,
            'valign': 'vcenter', 'align': 'center', 'border': 1,
        })

        header_style_gray = workbook.add_format({
            'font_name': 'Arial', 'font_size': 10, 'bold': True,
            'valign': 'vcenter', 'align': 'center', 'border': 1,
            'bg_color': '#d3d3d3',
        })

        serial_no_style = workbook.add_format({
            'font_name': 'Arial', 'font_size': 9,
            'valign': 'vcenter', 'align': 'center', 'border': 1,
        })

        label_cell_style = workbook.add_format({
            'font_name': 'Arial', 'font_size': 9,
            'valign': 'vcenter', 'align': 'left',
        })

        number_cell_style = workbook.add_format({
            'font_name': 'Arial', 'font_size': 9, 'right': 1,
            'valign': 'vcenter', 'align': 'right', 'num_format': '#,##0K'
        })

        footer_label_style = workbook.add_format({
            'font_name': 'Arial', 'font_size': 9, 'top': 1, 'bottom': 1,
            'valign': 'vcenter', 'align': 'left', 'bold': True,
        })

        footer_number_style = workbook.add_format({
            'font_name': 'Arial', 'font_size': 9, 'top': 1, 'bottom': 1, 'right': 1,
            'valign': 'vcenter', 'align': 'right', 'num_format': '#,##0K', 'bold': True,
        })

        red_font_style = workbook.add_format({
            'font_name': 'Arial', 'font_size': 9,
            'valign': 'vcenter', 'border': 1, 'color': 'red'
        })

        y_offset = 0
        row_no = 0
        sheet.merge_range(y_offset, 0, y_offset, 14, 'MR Request Compare Report', title_style)
        y_offset += 2
        sheet.write(y_offset, 0, _('From'), header_style_gray)
        sheet.write(y_offset, 1, self.date_from and str(self.date_from) or '', serial_no_style)
        y_offset += 1
        sheet.write(y_offset, 0, _('To'), header_style_gray)
        sheet.write(y_offset, 1, self.date_to and str(self.date_to) or '', serial_no_style)
        y_offset += 2
        # create header
        sheet.write(y_offset, 0, _('MR No.'), header_style_gray)
        sheet.write(y_offset, 1, _('Material Code'), header_style_gray)
        sheet.write(y_offset, 2, _('Material Name'), header_style_gray)
        sheet.write(y_offset, 3, _('Order Type'), header_style_gray)
        sheet.write(y_offset, 4, _('Request person'), header_style_gray)
        sheet.write(y_offset, 5, _('Department'), header_style_gray)
        sheet.write(y_offset, 6, _('Created Person'), header_style_gray)
        sheet.write(y_offset, 7, _('Request Qty'), header_style_gray)
        sheet.write(y_offset, 8, _('On Hand Qty'), header_style_gray)
        sheet.write(y_offset, 9, _('Reserve Qty'), header_style_gray)
        sheet.write(y_offset, 10, _('Done Qty'), header_style_gray)
        sheet.write(y_offset, 11, _('Required Date'), header_style_gray)
        sheet.write(y_offset, 12, _('Document Date'), header_style_gray)
        sheet.write(y_offset, 13, _('Transfer Status'), header_style_gray)
        sheet.write(y_offset, 14, _('Approval Status'), header_style_gray)
        count = 0
        len_of_records = len(records)

        for record in records:
            y_offset += 1

            sheet.write(y_offset, 0, record['mr_no'], serial_no_style)
            sheet.write(y_offset, 1, record['material_code'], serial_no_style)
            sheet.write(y_offset, 2, record['product_name'], serial_no_style)
            sheet.write(y_offset, 3, record['order_type'], serial_no_style)
            sheet.write(y_offset, 4, record['employee_name'], serial_no_style)
            sheet.write(y_offset, 5, record['department_name'], serial_no_style)
            sheet.write(y_offset, 6, record['created_person'], serial_no_style)
            sheet.write(y_offset, 7, record['request_qty'], serial_no_style)
            sheet.write(y_offset, 8, record['on_hand_qty'], serial_no_style)
            sheet.write(y_offset, 9, record['reserve_qty'], serial_no_style)
            sheet.write(y_offset, 10, record['done_qty'], serial_no_style)
            sheet.write(y_offset, 11, record['required_date'], serial_no_style)
            sheet.write(y_offset, 12, record['document_date'], serial_no_style)
            sheet.write(y_offset, 13, record['picking_status'], serial_no_style)
            sheet.write(y_offset, 14, record['approval_status'], serial_no_style)

            count += 1

        sheet.set_column(0, 14, 30)
        workbook.close()
        excel.seek(0)
        response.stream.write(excel.read())
        excel.close()
