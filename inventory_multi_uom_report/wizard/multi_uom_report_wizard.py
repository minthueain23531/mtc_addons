# Copyright 2019 Ecosoft Co., Ltd. (http://ecosoft.co.th)
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).

import xlsxwriter
from odoo import api, models, fields, _
from odoo.exceptions import UserError,ValidationError
from io import BytesIO


class MultiUomReportWizard(models.TransientModel):
    _name = "multi_uom.report.wizard"
    _description = "Multi UOM Report Wizard"

    date_range_id = fields.Many2one(comodel_name="date.range", string="Period")
    date_from = fields.Date(string="Start Date")
    date_to = fields.Date(string="End Date")
    location_id = fields.Many2one(
        comodel_name="stock.location", string="Location", required=False)
    product_ids = fields.Many2many(
        comodel_name="product.product", string="Products")
    category_id = fields.Many2one(
        comodel_name="product.category",
        string="Category",
        domain="[('category_level', '=', 'level_1')]"
    )

    group_category_id = fields.Many2one(
        comodel_name="product.category",
        string="Group Category"
    )

    sub_category_id = fields.Many2one(
        comodel_name="product.category",
        string="Sub Category"
    )

    # @api.onchange('category_id')
    # def _onchange_product(self):
    #     if self.category_id:
    #         product_tmpl_id = self.env['product.template'].search(
    #             [('categ_id', '=', self.category_id.id)])
    #         if product_tmpl_id:
    #             product_tmpl_id = tuple(product_tmpl_id.ids)
    #             return {'domain': {'product_ids': [('id', 'in', self.env["product.product"].
    #                                                 search(
    #                 [("product_tmpl_id", "in", product_tmpl_id), ("type", "=", "product")]).ids)]},
    #                     'value': {'product_ids': False}}
    #     if not self.category_id:
    #         self.update({
    #             'product_ids': False
    #         })
    #         return {'domain': {'product_ids': [('id', 'in', self.env["product.product"].search(
    #             [("active", "=", True), ("type", "=", "product")]).ids)]}}
    @api.onchange('category_id')
    def _onchange_category_id(self):
        self.group_category_id = False
        self.sub_category_id = False

    @api.onchange('group_category_id')
    def _onchange_group_category_id(self):
        self.sub_category_id = False

    @api.depends('category_id')
    def _compute_group_category_domain(self):
        for record in self:
            if record.category_id:
                record.group_category_domain = [
                    ('category_level', '=', 'level_2'),
                    ('parent_id', '=', record.category_id.id)
                ]
            else:
                record.group_category_domain = [('category_level', '=', 'level_2')]

    @api.depends('group_category_id')
    def _compute_sub_category_domain(self):
        for record in self:
            if record.group_category_id:
                record.sub_category_domain = [
                    ('category_level', '=', 'level_3'),
                    ('parent_id', '=', record.group_category_id.id)
                ]
            else:
                record.sub_category_domain = [('category_level', '=', 'level_3')]

    # Add these fields
    group_category_domain = fields.Char(compute='_compute_group_category_domain', store=False)
    sub_category_domain = fields.Char(compute='_compute_sub_category_domain', store=False)
    ########################

    @api.onchange("date_range_id")
    def _onchange_date_range_id(self):
        self.date_from = self.date_range_id.date_start
        self.date_to = self.date_range_id.date_end

    def print_report(self):
        self.ensure_one()

        return {
            'type': 'ir.actions.act_url',
            'url': '/multi_uom_report_wizard/download/excel?id=%s' % self.id,
            'target': 'new',
        }

    # Preview
    def action_preview(self):
        self.ensure_one()

        return {
            'type': 'ir.actions.act_url',
            'url': (
                '/inventory_multi_uom_report_wizard/preview'
                '?wizard_id=%s'
            ) % self.id,
            'target': 'new',
        }

    def get_data(self):
        condition_str = ""
        params = []

        if self.date_from and self.date_to:
            condition_str += " AND TO_CHAR(pt.create_date, 'YYYY-MM-DD') BETWEEN %s AND %s"
            params.extend([str(self.date_from), str(self.date_to)])

        # Category filter
        if self.category_id:
            condition_str += " AND pt.categ_id = %s"
            params.append(self.category_id.id)

        # Product filter
        if self.product_ids:
            pt_ids = tuple(self.product_ids.mapped('product_tmpl_id').ids)
            if pt_ids:
                condition_str += " AND pt.id IN %s"
                params.append(pt_ids)

        query = f"""
            SELECT 
            pt.id AS product_id,
            pt.default_code AS product_code,
            pt.name->>'en_US' AS product_name,
            pc.main_name AS main_category,
			pc.group_name AS group_category,
			pc.sub_name AS sub_category,
            pc.formula_type as formula,
            pc.short_name as short_name,
            pt.thick AS thick,
            pt.width AS width,
            pt.length AS length,
            pt.density AS density,
            pt.total_tan_qty AS total_ton_qty, 
            sale_uom.name->>'en_US' AS inventory_uom,
            uu.name->>'en_US' AS base_uom,
            (
                SELECT COALESCE(SUM(sq.quantity), 0)
                FROM stock_quant sq
                JOIN stock_location sl ON sl.id = sq.location_id
                JOIN product_product pp_sub ON pp_sub.id = sq.product_id
                WHERE pp_sub.product_tmpl_id = pt.id
                  AND sl.usage = 'internal'
            ) AS base_qty
            FROM 
            product_template pt
            INNER JOIN 
            product_category pc ON pc.id = pt.categ_id
            INNER JOIN 
            uom_uom uu ON uu.id = pt.uom_id
            INNER JOIN
			uom_uom sale_uom ON sale_uom.id=pt.inventory_uom_id
            WHERE 
            pt.type = 'consu'
                {condition_str}
            ORDER BY pt.default_code
        """

        self.env.cr.execute(query, tuple(params))
        records = self.env.cr.dictfetchall()

        if not records:
            raise ValidationError(_("There is no data."))

        return records

    def _prepare_report_data(self):
        self.ensure_one()

        records = self.get_data()
        report_lines = []

        for no, record in enumerate(records, start=1):

            base_qty = record.get('base_qty', 0) or 0
            total_ton_qty = record.get('total_ton_qty', 0) or 0

            formula = (record.get('formula') or '').lower()

            formula_display = {
                'type_1': '(Thickness_mm × Width_mm × Length_mm × Density_mm) / 1000',
                'type_2': 'Length × M per Kg (Net Weight) (Density) / 1000',
                'ton_to_nos': 'Ton To Nos',
                'none': 'No formula',
            }.get(formula, formula)

            base_uom = record.get('base_uom') or ''

            display_uom = record.get('uom', '')

            display_ratio = total_ton_qty
            qty = 0

            if formula in ['type_1', 'type_2']:

                display_uom = display_uom or base_uom

                qty = (
                    base_qty / total_ton_qty
                    if total_ton_qty
                    else 0
                )

            elif formula in ['none', '']:

                display_uom = base_uom
                qty = base_qty

            elif formula == 'ton_to_nos':

                product_template_id = record.get('product_id')

                if product_template_id:

                    product = self.env['product.product'].search(
                        [
                            (
                                'product_tmpl_id',
                                '=',
                                product_template_id
                            )
                        ],
                        limit=1
                    )

                    other_uoms = [
                        uom.name
                        for uom in product.allow_uom_ids
                        if uom.name != base_uom
                    ]

                    other_ratio = [
                        uom.ratio
                        for uom in product.allow_uom_ids
                        if uom.name != base_uom
                    ]

                    display_ratio = (
                        other_ratio[0]
                        if other_ratio
                        else 1
                    )

                    display_uom = (
                        other_uoms[0]
                        if other_uoms
                        else base_uom
                    )

                    qty = display_ratio * base_qty

                else:

                    qty = base_qty
                    display_ratio = 1
                    display_uom = base_uom

            report_lines.append({
                'no': no,

                'product_id': record.get('product_id'),

                'product_code': record.get('product_code') or '',
                'product_name': record.get('product_name') or '',

                'main_category': record.get('main_category') or '',
                'group_category': record.get('group_category') or '',
                'sub_category': record.get('sub_category') or '',

                'short_name': record.get('short_name') or '',

                'formula': formula_display,

                'thick': record.get('thick') or 0,
                'width': record.get('width') or 0,
                'length': record.get('length') or 0,
                'density': record.get('density') or 0,

                'uom_ratio': display_ratio,

                'qty': qty,
                'uom': record.get('inventory_uom') or display_uom,

                'base_qty': base_qty,
                'base_uom': base_uom,
            })

        return {
            'lines': report_lines,
            'count': len(report_lines),
        }

    def get_xlsx(self, response):
        records = self.get_data()
        excel = BytesIO()
        workbook = xlsxwriter.Workbook(excel, {'in_memory': True})
        sheet = workbook.add_worksheet('Sheet1')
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
        row_no = 0
        sheet.merge_range(y_offset, 0, y_offset, 6, 'Inventory Multi UOM Report', format_title_center)
        y_offset += 2
        sheet.write(y_offset, 0, _('From'), format_filter_left_bold)
        sheet.write(y_offset, 1, self.date_from and str(self.date_from) or '', format_filter_right_bold)
        y_offset += 1
        sheet.write(y_offset, 0, _('To'), format_filter_left_bold)
        sheet.write(y_offset, 1, self.date_to and str(self.date_to) or '', format_filter_right_bold)
        y_offset += 1

        y_offset += 1
        sheet.set_column(y_offset, 0, 18)
        sheet.write(y_offset, 0, _('Product Code'), format_header_center_gray)
        sheet.set_column(y_offset, 1, 50)
        sheet.write(y_offset, 1, _('Product Name'), format_header_center_gray)
        sheet.set_column(y_offset, 2, 30)
        sheet.write(y_offset, 2, _('Main Category'), format_header_center_gray)
        sheet.set_column(y_offset, 3, 30)
        sheet.write(y_offset, 3, _('Group Category'), format_header_center_gray)
        sheet.set_column(y_offset, 4, 30)
        sheet.write(y_offset, 4, _('Sub Category'), format_header_center_gray)
        sheet.set_column(y_offset, 5, 50)
        sheet.write(y_offset, 5, _('Short Name'), format_header_center_gray)
        sheet.set_column(y_offset, 6, 30)
        sheet.write(y_offset, 6, _('Formula'), format_header_center_gray)
        sheet.set_column(y_offset, 7, 10)
        sheet.write(y_offset, 7, _('Thickness'), format_header_center_gray)
        sheet.set_column(y_offset, 8, 10)
        sheet.write(y_offset, 8, _('Width'), format_header_center_gray)
        sheet.set_column(y_offset, 9, 10)
        sheet.write(y_offset, 9, _('Length'), format_header_center_gray)
        sheet.set_column(y_offset, 10, 10)
        sheet.write(y_offset, 10, _('Density'), format_header_center_gray)
        sheet.set_column(y_offset, 11, 15)
        sheet.write(y_offset, 11, _('UOM Ratio'), format_header_center_gray)
        sheet.set_column(y_offset, 12, 15)
        sheet.write(y_offset, 12, _('QTY'), format_header_center_gray)
        sheet.set_column(y_offset, 13, 20)
        sheet.write(y_offset, 13, _('UOM'), format_header_center_gray)
        sheet.set_column(y_offset, 14, 20)
        sheet.write(y_offset, 14, _('Base Qty'), format_header_center_gray)
        sheet.set_column(y_offset, 15, 20)
        sheet.write(y_offset, 15, _('Base UOM'), format_header_center_gray)

        count = 0
        rec_count = 0
        for record in records:
            y_offset += 1
            base_qty = record.get('base_qty', 0) or 0
            total_ton_qty = record.get('total_ton_qty', 0) or 0
            formula = (record.get('formula') or '').lower()
            formula_display = {
                'type_1': '(Thickness_mm × Width_mm × Length_mm × Density_mm) / 1000',
                'type_2': 'Length × M per Kg (Net Weight) (Density) / 1000',
                'ton_to_nos': 'Ton To Nos',
                'none': 'No formula',
            }.get(formula, formula)
            base_uom = record.get('base_uom')
            display_uom = record.get('uom', '')  # default for type_1/type_2

            if formula in ['type_1', 'type_2']:
                display_uom = display_uom or base_uom
                qty = base_qty / total_ton_qty if total_ton_qty else 0
            elif formula in ['none', '']:
                display_uom = base_uom
                qty = base_qty
            elif formula == 'ton_to_nos':
                product_template_id = record.get('product_id')
                if product_template_id:
                    product = self.env['product.product'].search([('product_tmpl_id', '=', product_template_id)],
                                                                 limit=1)
                    other_uoms = [uom.name for uom in product.allow_uom_ids if uom.name != base_uom]
                    other_ratio = [uom.ratio for uom in product.allow_uom_ids if uom.name != base_uom]
                    display_ratio= other_ratio[0] if other_ratio else 1
                    display_uom = other_uoms[0] if other_uoms else base_uom
                    qty = display_ratio * base_qty
                else:
                    qty = base_qty
                    display_ratio = 1
                    display_uom = base_uom

            sheet.write(y_offset, 0, record['product_code'], format_data)
            sheet.write(y_offset, 1, record['product_name'], format_data)
            sheet.write(y_offset, 2, record['main_category'], format_data)
            sheet.write(y_offset, 3, record['group_category'], format_data)
            sheet.write(y_offset, 4, record['sub_category'], format_data)
            sheet.write(y_offset, 5, record['short_name'], format_data)
            sheet.write(y_offset, 6, formula_display, format_data)
            sheet.write(y_offset, 7, record['thick'], format_data_right_justify)
            sheet.write(y_offset, 8, record['width'], format_data_right_justify)
            sheet.write(y_offset, 9, record['length'], format_data_right_justify)
            sheet.write(y_offset, 10, record['density'], format_data_right_justify)
            if formula != 'ton_to_nos':
                sheet.write(y_offset, 11, record['total_ton_qty'], format_data_right_justify)
            else:
                sheet.write(y_offset, 11, display_ratio, format_data_right_justify)
            sheet.write(y_offset, 12, qty, format_data_right_justify)
            sheet.write(y_offset, 13, record['inventory_uom'], format_data)
            sheet.write(y_offset, 14, record['base_qty'], format_data_right_justify)
            sheet.write(y_offset, 15, record['base_uom'], format_data)
            count += 1
            rec_count += 1

        workbook.close()
        excel.seek(0)
        response.stream.write(excel.read())
        excel.close()
