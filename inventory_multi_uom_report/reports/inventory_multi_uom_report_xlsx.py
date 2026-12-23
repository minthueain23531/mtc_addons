# Copyright 2019 Ecosoft Co., Ltd. (http://ecosoft.co.th)
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).

import logging

from odoo import models, _


_logger = logging.getLogger(__name__)


class InventoryMultiUOmReportXlsx(models.AbstractModel):
    _name = "report.inventory_multi_uom_report.report_multi_uom_report_xlsx"
    _description = "Inventory Multi UOM Report XLSX"
    _inherit = "report.report_xlsx.abstract"

    def generate_xlsx_report(self, workbook, data, objects):
        records = objects.get_data()
        #################Define Format############
        format_title = workbook.add_format({
            'bold': True,
            'align': 'center',
            'font_size': 14,
        })
        format_header = workbook.add_format({
            'bold': True,
            'bg_color': '#FFFFCC',
            'border': True
        })
        format_header_right = workbook.add_format({
            'bold': True,
            'bg_color': '#FFFFCC',
            'border': True,
            'align': 'right'
        })
        format_title_center = workbook.add_format({
            'bold': True,
            'bg_color': '#FFFFFF',
            'border': True,
            'align': 'center',
            'font_size': 12,
        })
        format_header_center = workbook.add_format({
            'bold': True,
            'bg_color': '#FFFFFF',
            'border': True,
            'align': 'center',
            'font_size': 9,
        })
        format_header_center_blue = workbook.add_format({
            'bold': True,
            'bg_color': '#99c1f2',
            'border': True,
            'align': 'center',
            'font_size': 9,
        })
        format_header_center_gray = workbook.add_format({
            'bold': True,
            'bg_color': '#d3d3d3',
            'border': True,
            'align': 'center',
            'font_size': 9,
        })

        format_data = workbook.add_format({
            'border': True,
            'align': 'center',
            'font_size': 9,
        })
        format_data_right_justify = workbook.add_format({
            'border': True,
            'align': 'right',
            'font_size': 9,
        })

        currency_format = workbook.add_format({
            'num_format': '#,##0.00',
            'border': True,
            'align': 'right',
            'font_size': 9,
        })
        currency_format_gray = workbook.add_format({
            'num_format': '#,##0.00',
            'border': True,
            'align': 'right',
            'font_size': 9,
            'bg_color': '#d3d3d3',
        })
        format_filter_left_bold = workbook.add_format({
            'border': True,
            'align': 'left',
            'bold': True,
        })
        format_filter_right_bold = workbook.add_format({
            'border': True,
            'align': 'right',
            'bold': True,
        })
        #############################
        y_offset = 0
        sheet = workbook.add_worksheet('sheet')
        row_no = 0
        sheet.merge_range(y_offset, 0, y_offset, 6, 'Inventory Multi UOM Report', format_title_center)
        y_offset += 2
        sheet.write(y_offset, 0, _('From'), format_filter_left_bold)
        sheet.write(y_offset, 1,objects.date_from and str(objects.date_from) or '', format_filter_right_bold)
        y_offset += 1
        sheet.write(y_offset, 0, _('To'), format_filter_left_bold)
        sheet.write(y_offset, 1,str(objects.date_to) or '', format_filter_right_bold)
        y_offset += 1

        y_offset += 1
        sheet.set_column(y_offset, 0, 15)
        sheet.write(y_offset, 0, _('Product Name'), format_header_center_gray)
        sheet.set_column(y_offset, 1, 10)
        sheet.write(y_offset, 1, _('Product Code'), format_header_center_gray)
        sheet.set_column(y_offset, 2, 10)
        sheet.write(y_offset, 2, _('QTY'), format_header_center_gray)
        sheet.set_column(y_offset, 3, 10)
        sheet.write(y_offset, 3, _('UOM'), format_header_center_gray)
        sheet.set_column(y_offset,4, 10)
        sheet.write(y_offset, 4, _('Inventory Valuation Amount'), format_header_center_gray)
        sheet.set_column(y_offset,5, 15)
        sheet.write(y_offset, 5, _('Purchase Qty'), format_header_center_gray)
        sheet.set_column(y_offset, 6, 20)
        sheet.write(y_offset, 6, _('Purchase UOM'), format_header_center_gray)

        for record in records:
            y_offset += 1
            pt_name = record['pt_name']['en_US']
            uom_name = record['uom_name']['en_US']
            po_uom = record['po_uom']['en_US']
            sheet.write(y_offset, 0, pt_name, format_data)
            sheet.write(y_offset, 1, record['pt_code'], format_data)
            sheet.write(y_offset, 2, record['qty'], format_data_right_justify)
            sheet.write(y_offset, 3, uom_name, format_data_right_justify)
            sheet.write(y_offset, 4, record['val'], format_data_right_justify)
            sheet.write(y_offset, 5, str(record['qty_po']),  format_data_right_justify)
            sheet.write(y_offset, 6, po_uom, format_data_right_justify)

