# -*- coding: utf-8 -*-
from odoo import models, fields, api, _
from datetime import date, datetime, time
from dateutil.relativedelta import relativedelta
from odoo.exceptions import UserError
from io import BytesIO
import xlsxwriter


class MrpOrderReportWizard(models.TransientModel):
    _name = 'wizard.mrp.order.report'
    _description = 'Productivity Status Report'

    def _company_id_domain(self):
        return [('id', 'in', self.env.user.company_ids.ids)]

    company_id = fields.Many2one('res.company', 'Company', domain=_company_id_domain,
                                 default=lambda self: self.env.user.company_id.id)
    date_from = fields.Date(string="Date From")
    date_to = fields.Date(string="Date To")
    category_id = fields.Many2one('product.category', 'Product Category')
    product_id = fields.Many2one('product.product', string='Product',domain="['|', ('company_id', '=', False), ('company_id', '=', company_id)]")

    def print_report(self):
        report_name = 'Monthly Productivity Status Report'
        # records = self.get_mrp_orders
        return {
            'type': 'ir.actions.act_url',
            'url': '/download/excel?id=%s&model=%s&report_name=%s' % (self.id, self._name, report_name),
            'target': 'new',
        }


    def get_data(self):
        condition_str = " "
        # import pdb
        # pdb.set_trace()
        if self.company_id:
            condition_str += " and mp.company_id = " + str(self.company_id.id)

        if self.date_from and self.date_to:
            condition_str += " and TO_CHAR(mp.date_start, 'YYYY-MM-DD') between '" + str(self.date_from) + "' and '" + \
                             str(self.date_to) + "'"

        if self.category_id:
            condition_str += " and pt.categ_id = " + str(self.category_id.id)

        if self.product_id:
            pt_ids = tuple(self.product_ids.ids)
            if len(self.product_ids) == 1:
                condition_str += " and mp.product_id in ({})".format(pt_ids[0])
            else:
                condition_str += " and mp.product_id in {}".format(pt_ids)

        # if self.customer_ids:
        #     cust_ids = tuple(self.customer_ids.ids)
        #     if len(cust_ids) == 1:
        #         condition_str += " and so.partner_id in ({})".format(cust_ids[0])
        #     else:
        #         condition_str += " and so.partner_id in {}".format(cust_ids)

        # if self.sales_channel_id:
        #     channel_ids = tuple(self.sales_channel_id.ids)
        #     if len(self.sales_channel_id) == 1:
        #         condition_str += " and so.sales_channel_id in ({})".format(channel_ids[0])
        #     else:
        #         condition_str += " and so.sales_channel_id in {}".format(channel_ids)
        # if self.township_id:
        #     township_ids = tuple(self.township_id.ids)
        #     if len(self.township_id) == 1:
        #         condition_str += " and partner.township_id in ({})".format(township_ids[0])
        #     else:
        #         condition_str += " and partner.township_id in {}".format(township_ids)

        # if self.user_ids:
        #     user_id = tuple(self.user_ids.ids)
        #     if len(user_id) == 1:
        #         condition_str += " and so.user_id in ({})".format(user_id[0])
        #     else:
        #         condition_str += " and so.user_id in {}".format(user_id)
        #
        #
        # if self.sale_team_ids:
        #     team_ids = tuple(self.sale_team_ids.ids)
        #     if len(self.sale_team_ids) == 1:
        #         condition_str += " and so.team_id in ({})".format(team_ids[0])
        #     else:
        #         condition_str += " and so.team_id in {}".format(team_ids)

        self.env.cr.execute("""     
                            select TO_CHAR(mp.date_start, 'YYYY-MM-DD') as date_start,     
                            mp.name as job_order_no,
							pt.old_code as product_code,
							pt.name ->> 'en_US'as product_name,
							mp.product_qty as monthly_prod_qty
                            from mrp_production as mp
                            left join product_product pp on pp.id = mp.product_id
                            left join product_template pt on pt.id = pp.product_tmpl_id
						    left join product_category pc on pc.id = pt.categ_id
						    where mp.state in ('done')

                      """ + condition_str + """ order by mp.date_start """)
        records = self.env.cr.dictfetchall()

        if not records:
            raise UserError(_('There is no data.'))
        return records

    def get_month(self):
        date_format = self.date_form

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


        y_offset = 0
        row_no = 0
        sheet.merge_range(y_offset, 0, y_offset, 6, 'EXCELLENT OFFICE AUTOMATION COMPANY LIMITED', header_style)
        y_offset += 1
        sheet.merge_range(y_offset, 0, y_offset, 6, 'Monthly Productivity Status Report', header_style)
        y_offset += 1
        sheet.merge_range(y_offset, 0, y_offset, 6, self.date_from and str(self.date_from) or '', header_style)
        y_offset += 3
        sheet.write(y_offset, 0, _('From'), header_style_gray)
        sheet.write(y_offset, 1, self.date_from and str(self.date_from) or '', serial_no_style)
        y_offset += 1
        sheet.write(y_offset, 0, _('To'), header_style_gray)
        sheet.write(y_offset, 1, self.date_to and str(self.date_to) or '', serial_no_style)
        y_offset += 2
        # create header
        sheet.write(y_offset, 0, _('No'), header_style_gray)
        sheet.write(y_offset, 1, _('Job Order No'), header_style_gray)
        sheet.write(y_offset, 2, _('Product Code'), header_style_gray)
        sheet.write(y_offset, 3, _('Product Name'), header_style_gray)
        sheet.write(y_offset, 4, _('Monthly Production Qty'), header_style_gray)
        sheet.write(y_offset, 5, _('Customer Name'), header_style_gray)
        sheet.write(y_offset, 6, _('Remarks'), header_style_gray)

        count = 0
        rec_count = 1
        len_of_records = len(records)

        for record in records:
            y_offset += 1
            sheet.write(y_offset, 0, rec_count, serial_no_style)
            sheet.write(y_offset, 1, record['job_order_no'], serial_no_style)
            sheet.write(y_offset, 2, record['product_code'], serial_no_style)
            sheet.write(y_offset, 3, record['product_name'], serial_no_style)
            sheet.write(y_offset, 4, record['monthly_prod_qty'], serial_no_style)
            sheet.write(y_offset, 5, "", serial_no_style)
            sheet.write(y_offset, 6, "", serial_no_style)


            count += 1
            rec_count += 1

        sheet.set_column(0, 0, 10)
        sheet.set_column(1, 2, 25)
        sheet.set_column(3,3,50)
        sheet.set_column(4,6,25)
        workbook.close()
        excel.seek(0)
        response.stream.write(excel.read())
        excel.close()



