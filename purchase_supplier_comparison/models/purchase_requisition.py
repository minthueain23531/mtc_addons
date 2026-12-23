import base64
import json
from itertools import chain

from odoo import fields, models, _
from odoo.exceptions import UserError
from odoo.addons.purchase_supplier_comparison.data.purchase_supplier_comparison_spreadsheet_template import \
    SPREADSHEET_TEMPLATE


class PurchaseRequisition(models.Model):
    _inherit = 'purchase.requisition'

    trade_term_id = fields.Many2one('trade.term',string='Trade Term')
    shipment_date = fields.Datetime(string='Shipment Date')
    invoice_method_id = fields.Many2one('invoice.method',string='Invoice Method')
    price_validity = fields.Char(string="Price Validity")

    def action_generate_supplier_spreadsheet(self):
        self._create_supplier_comparison_spreadsheet()

    def _create_supplier_comparison_spreadsheet(self):
        if len(self.mapped('purchase_request_id')) > 1:
            raise UserError(_("Purchase Request must be unique."))
        if len(self.mapped('vendor_id')) != len(self):
            raise UserError(_("Purchase Agreements Vendor must be unique."))
        file_name = f"Supplier Comparison - {self.env.user.partner_id.name} - {fields.Datetime.now()}"
        data = self._spread_sheet_parser()
        self.create_spreadsheet(file_name=file_name, sheet_data=json.dumps(data))

    def create_spreadsheet(self, sheet_data, file_name="Supplier Comparison"):
        document_id = self.env["documents.document"].create(
            {
                "name": file_name,
                "spreadsheet_data": sheet_data,  # json.dumps(sheet_data),
                "handler": "spreadsheet",
                "mimetype": "application/o-spreadsheet",
            }
        )
        return document_id.action_open_spreadsheet()

    def _get_next_column(self, cell_key, step=1):
        """
        Get the next column character from a given Excel-style cell key.
        Handles multi-letter columns properly (e.g., "Z" -> "AA", "AZ" -> "BA").
        Allows stepping multiple columns ahead.
        """
        selector_vendor_cell = ''
        column_part = ''.join(filter(str.isalpha, cell_key))  # Extract column letters
        row_part = ''.join(filter(str.isdigit, cell_key))  # Extract row number

        if not column_part or not row_part:
            return cell_key  # Return as is if invalid

        # Convert column name to a number (A=1, B=2, ..., Z=26, AA=27, etc.)
        column_number = 0
        for char in column_part:
            column_number = column_number * 26 + (ord(char) - ord('A') + 1)

        # Increment column number by `step`
        column_number += step

        # Convert back to column letters
        next_column = ""
        while column_number > 0:
            column_number, remainder = divmod(column_number - 1, 26)
            next_column = chr(ord('A') + remainder) + next_column

        return f"{next_column}{row_part}", next_column, int(row_part)  # Combine new column with row number

    def _get_next_row(self, cell_key, step=1):
        """
        Get the next row from a given Excel-style cell key.
        Keeps the column the same and increases the row number.
        """
        column_part = ''.join(filter(str.isalpha, cell_key))  # Extract column letters
        row_part = ''.join(filter(str.isdigit, cell_key))  # Extract row number

        if not column_part or not row_part:
            return cell_key  # Return as is if invalid

        next_row = int(row_part) + step  # Increment the row number

        return f"{column_part}{next_row}", column_part, next_row  # Return updated cell key

    def _related_formula_for_spreadsheet(self, vendor_cells, selector_vendor_cell, indexer):
        """
        Supplier Name, Vendor-A,Vendor-B,Vendor-C,Vendor-D,Vendor-E,etc...
        Trade Terms, Trade-A,Trade-B,Trade-C,Trade-D,Trade-E,etc...

        Selector Vendor, Vendor-C
        Trade Terms, Trade-C
        --------------------------------------------------------
        if you choose select vendor cell in the spreadsheet will be change also ['Trade Terms', 'Country Origin', 'Documents Need']
        this function for  related function like below.
        --------------------------------------------------------
         =IFS(L29=L10, L11,L29=O10, O11,L29=R10, R11)
         =IFS(L29=L10, L11,L29=O10, O11,L29=R10, R11)
         -------------------------------------------------------
         # Find the index of the under_total_item in the list
        # indexer = under_total_list.index(under_total_item)
        # under_total_list = ['Trade Terms', 'Country Origin', 'Documents Need']
        # under_total_list = 'Trade Terms'
         -------------------------------------------------------
        :param self: purchase.request(1,2,3)
        :param under_total_list:
        :param under_total_item:
        :param vendor_cells:
        :param selector_vendor_cell:
        :return:
        """

        # Start building the formula
        formula = '=IFS('
        part_formula = []

        # Loop through vendor cells and generate the formula parts
        for i, vendor_cell in enumerate(vendor_cells):
            next_row_cell = self._get_next_row(vendor_cell, step=indexer)[
                0]  # Get the next row cell value (e.g., L11 for L10)
            part_formula.append(f'{selector_vendor_cell}={vendor_cell}, {next_row_cell}')

        # Combine all the parts and close the formula
        formula += ', '.join(part_formula) + ')'

        # Return the formula in a dictionary
        return {'content': formula}

    def _spread_sheet_parser(self):
        data = SPREADSHEET_TEMPLATE
        CELLS = data['sheets'][0]['cells']
        DATA_VALIDATION_RULES = data['sheets'][0]['dataValidationRules']
        MERGES = data['sheets'][0]['merges']
        STYLES = data['sheets'][0]['styles']

        # date
        today_date = fields.Date.today().strftime("%d/%m/%Y")  # Example: "21/02/2024"
        CELLS['A7'] = {'content': f"Date.日期 :   {today_date}"}
        CELLS['A8'] = {'content': f"Inquiry No. 詢價編號 : -"}
        CELLS['A9'] = {'content': f"No. 編號 : {fields.Date.today().strftime('%d%m%Y')}"}

        # L10,O10,R10 - supplier name
        last_data = 'L10'
        row_part = 10
        next_column = 'L'

        # line row counter
        line_product_line_char, line_product_line_counter = 'A', 22
        line_temp_cell_number = f"{line_product_line_char}{line_product_line_counter}"
        line_product_line_char_start, line_product_line_counter_start, line_temp_cell_number_start = line_product_line_char, line_product_line_counter, line_temp_cell_number
        line_counter = 0
        upward_cells = list()

        supplier_specs = [
            {"content": f"Unit Price"},
            {"content": "Discount 折扣"},
            {"content": "Amount 金額"}
        ]
        supplier_spec_cell_number, supplier_spec_product_line_char, supplier_spec_product_line_counter = 'L21', 'L', 21
        vendor_cells = list()
        for rec in self:
            vendor_id = rec.vendor_id
            pr_id = rec.purchase_request_id
            upward_cells.extend([
                {"content": vendor_id.display_name or '-'},
                {"content": vendor_id.supplier_mill_name or '-'},
                {"content": pr_id.payment_term_id.display_name or '-'},
                {"content": vendor_id.country_id.display_name or '-'},
                {"content": 'Payment Terms'},
                {"content": ''},  # f'{fields.Date.to_string(pr_id.shipment_date)}'},  # shippment date
                {"content": 'Actual'},
                {"content": '-'},
                {"content": rec.currency_id.display_name or '-'},
                {"content": pr_id.remark or '-'},
                {"content": f'{fields.Date.to_string(rec.create_date)}'},
            ])
            for index, upward_cell in enumerate(upward_cells):
                new_cell = f"{next_column}{row_part + index}"
                temp_merge_start = new_cell
                CELLS[new_cell] = upward_cell
                merge_and_style_one = f"{temp_merge_start}:{self._get_next_column(new_cell, step=2)[0]}"
                MERGES.append(merge_and_style_one)  # Skip 3 column each time

                if index==0:
                    STYLES[merge_and_style_one] =22
                else:
                    STYLES[merge_and_style_one] = 5


            upward_cells.clear()
            vendor_cells.append(last_data)
            last_data, next_column, row_part = self._get_next_column(last_data, step=3)  # Skip 3 column each time

            # supplier_specs
            for supplier_spec in supplier_specs:
                CELLS[supplier_spec_cell_number] = supplier_spec
                STYLES[supplier_spec_cell_number] = 8
                supplier_spec_cell_number, supplier_spec_product_line_char, supplier_spec_product_line_counter = self._get_next_column(
                    supplier_spec_cell_number, step=1)

        rec = self[0]
        purchase_request_id = rec.purchase_request_id
        for index, line_id in enumerate(purchase_request_id.request_line_ids):
            line_counter += 1
            temp_cell_number, product_line_char, product_line_counter = line_temp_cell_number, line_product_line_char, line_product_line_counter
            line_vals = [
                {'content': f"{line_counter}"},
                {"content": f"{line_id.product_id.display_name}"},
                {"content": f"{line_id.description}"},
                {"content": f"{purchase_request_id.display_name}"},
                {"content": f"{fields.Date.to_string(purchase_request_id.date)}"},
                {"content": f"Required Date"},
                {"content": f"{rec.picking_type_id.display_name}"},
                {"content": f"Unit"},
                {"content": f"{line_id.qty}"},
                {"content": f"Stock Balance"},
                {"content": f"{line_id.unit_price}"},
            ]
            supplier_line = []
            for rec in self:
                requisition_line_id = rec.line_ids.filtered(lambda x: x.product_id == line_id.product_id)
                supplier_line.extend([
                    {'content': f"{requisition_line_id.price_unit}"},
                    {"content": "-"},
                    {"content": f"{line_id.qty * requisition_line_id.price_unit}"}
                ])
            line_vals.extend(supplier_line)
            for line_val in line_vals:
                CELLS[temp_cell_number] = line_val
                temp_cell_number, product_line_char, product_line_counter = self._get_next_column(temp_cell_number,
                                                                                                  step=1)
            line_product_line_char, line_product_line_counter = 'A', line_product_line_counter + 1
            line_temp_cell_number = f"{line_product_line_char}{line_product_line_counter}"

        # total amount
        CELLS[line_temp_cell_number] = {'content': 'Total Amount'}
        total_amount_merge_styles = f"{line_temp_cell_number}:{self._get_next_column(line_temp_cell_number, step=10)[0]}"
        MERGES.append(total_amount_merge_styles)
        STYLES[total_amount_merge_styles] = 8
        line_temp_cell_number, line_product_line_char, line_product_line_counter = self._get_next_column(
            line_temp_cell_number, step=10)

        # line_total_amount_merge_styles = f"{self._get_next_column(line_temp_cell_number, step=8)[0]}:{self._get_next_column(line_temp_cell_number, step=2)[0]}"
        # STYLES[line_total_amount_merge_styles] = 8

        CELLS[line_temp_cell_number] = {
            'content': f'=SUM({line_product_line_char}{line_product_line_counter_start}:{line_product_line_char}{line_product_line_counter - 1})'}
        for index,rec in enumerate(self):
            line_total_amount_merge_styles = f"{self._get_next_column(line_temp_cell_number, step=1)[0]}:{self._get_next_column(line_temp_cell_number, step=3)[0]}"
            STYLES[line_total_amount_merge_styles] = 8
            line_temp_cell_number, line_product_line_char, line_product_line_counter = self._get_next_column(line_temp_cell_number, step=3)  # Skip 3 column each time
            CELLS[line_temp_cell_number] = {
                'content': f'=SUM({line_product_line_char}{line_product_line_counter_start}:{line_product_line_char}{line_product_line_counter - 1})'}

        # under total
        # vendor_cells
        under_totals = [
            {'content': 'Select Vendor'},
            {'content': 'Country Origin'},
            {'content': 'Trade Terms'},
            {'content': 'Documents Need'},
            {'content': 'Reason'},
            {'content': 'Cost Savings'},
            {'content': 'Savings % 節約% :'},
            {'content': 'Purpose'},
        ]
        under_totals_values = list(chain(*[list(tt.values()) for tt in under_totals]))[0:3]
        # selector vendor cells
        selector_vendor_cell = None
        for under_total in under_totals:
            line_product_line_counter += 1
            line_product_line_char = 'A'
            line_temp_cell_number = f"{line_product_line_char}{line_product_line_counter}"
            CELLS[line_temp_cell_number] = under_total
            under_total_style_merge = f"{line_temp_cell_number}:{self._get_next_column(line_temp_cell_number, step=10)[0]}"
            MERGES.append(under_total_style_merge)
            STYLES[under_total_style_merge] = 5
            line_temp_cell_number, line_product_line_char, line_product_line_counter = self._get_next_column(
                line_temp_cell_number, step=11)
            CELLS[line_temp_cell_number] = {'content': ''}  # free input
            merge_style_abc_content = f"{line_temp_cell_number}:{self._get_next_column(line_temp_cell_number, step=(len(self) * 3)-1)[0]}"
            MERGES.append(merge_style_abc_content)
            STYLES[merge_style_abc_content] = 5
            if under_total.get('content') == 'Select Vendor':
                selector_vendor_cell = line_temp_cell_number
                DATA_VALIDATION_RULES.append({'criterion': {'type': 'isValueInRange',
                                                            'values': [f'{vendor_cells[0]}:{vendor_cells[-1]}'],
                                                            'displayStyle': 'arrow'},
                                              'ranges': [f'{line_temp_cell_number}']})
                CELLS[line_temp_cell_number] = {'content': f'{rec.vendor_id.display_name}'}
            elif under_total.get('content') in under_totals_values and selector_vendor_cell is not None:
                index = under_totals.index(under_total)
                result = self._related_formula_for_spreadsheet(vendor_cells, selector_vendor_cell, indexer=index + 1)
                CELLS[line_temp_cell_number] = result
            else:
                continue

        border_totals = [
            [{'content': 'Selection Criteria'},
             [{'content': f'{index + 1}'} for index, rec in enumerate(self)]],
            [{'content': 'Price'}, [{'content': ''} for rec in self]],
            [{'content': 'Quality'}, [{'content': ''} for rec in self]],
            [{'content': 'Service'}, [{'content': ''} for rec in self]],
            [{'content': 'On-time delivery'},
             [{'content': ''} for rec in self]],
            [{'content': 'After sale/service activities'},
             [{'content': '-'} for rec in self]],
            [{'content': 'Other'}, [{'content': ''} for rec in self]],
            [{'content': 'Total Score'}, [{'content': ''} for rec in self]],
        ]
        for content, single_line_vals in border_totals:
            line_product_line_counter += 1
            line_product_line_char = 'A'
            line_temp_cell_number = f"{line_product_line_char}{line_product_line_counter}"
            if border_totals[0][0] == content:
                #     style 8
                border_totals_line_total_amount_merge_styles = f"{line_temp_cell_number}:{self._get_next_column(line_temp_cell_number, step=10)[0]}"
                STYLES[border_totals_line_total_amount_merge_styles] = 8
            CELLS[line_temp_cell_number] = content
            MERGES.append(f"{line_temp_cell_number}:{self._get_next_column(line_temp_cell_number, step=10)[0]}")
            line_temp_cell_number, line_product_line_char, line_product_line_counter = self._get_next_column(
                line_temp_cell_number, step=11)
            for index, rec in enumerate(single_line_vals):
                CELLS[line_temp_cell_number] = rec
                MERGES.append(f"{line_temp_cell_number}:{self._get_next_column(line_temp_cell_number, step=2)[0]}")
                line_temp_cell_number, line_product_line_char, line_product_line_counter = self._get_next_column(line_temp_cell_number, step=3)

        line_product_line_counter += 1
        line_product_line_char = 'A'
        line_temp_cell_number = f"{line_product_line_char}{line_product_line_counter}"
        CELLS[line_temp_cell_number] = {"content": "5 = Outstanding, 4 = Excellent, 3 = Good, 2 = Normal, 1 = Poor"}
        MERGES.append(f"{line_temp_cell_number}:{self._get_next_column(line_temp_cell_number, step=(len(self)*3)+10)[0]}")

        # Prepared by
        line_product_line_counter += 1
        line_temp_cell_number, line_product_line_char, line_product_line_counter = self._get_next_row(
            line_temp_cell_number, step=2)
        line_temp_cell_number, line_product_line_char, line_product_line_counter = self._get_next_column(
            line_temp_cell_number, step=1)
        temp_line_temp_cell_number, temp_line_product_line_char, temp_line_product_line_counter = line_temp_cell_number, line_product_line_char, line_product_line_counter
        CELLS[line_temp_cell_number] = {"content": "Prepared by"}
        line_temp_cell_number, line_product_line_char, line_product_line_counter = self._get_next_row(
            line_temp_cell_number, step=2)
        CELLS[line_temp_cell_number] = {"content": "Name : "}
        CELLS[self._get_next_column(line_temp_cell_number, step=1)[0]] = {
            'content': self.env.user.partner_id.display_name}
        line_temp_cell_number, line_product_line_char, line_product_line_counter = self._get_next_row(
            line_temp_cell_number, step=2)
        CELLS[line_temp_cell_number] = {"content": "Positions : "}
        CELLS[self._get_next_column(line_temp_cell_number, step=1)[0]] = {'content': '-'}

        # Verified by
        line_temp_cell_number, line_product_line_char, line_product_line_counter = self._get_next_column(
            temp_line_temp_cell_number, step=8)
        temp_line_temp_cell_number, temp_line_product_line_char, temp_line_product_line_counter = line_temp_cell_number, line_product_line_char, line_product_line_counter
        CELLS[line_temp_cell_number] = {"content": "Verified by"}
        line_temp_cell_number, line_product_line_char, line_product_line_counter = self._get_next_row(
            line_temp_cell_number, step=2)
        CELLS[line_temp_cell_number] = {"content": "Name : "}
        CELLS[self._get_next_column(line_temp_cell_number, step=1)[0]] = {'content': '-'}
        line_temp_cell_number, line_product_line_char, line_product_line_counter = self._get_next_row(
            line_temp_cell_number, step=2)
        CELLS[line_temp_cell_number] = {"content": "Positions : "}
        CELLS[self._get_next_column(line_temp_cell_number, step=1)[0]] = {'content': '-'}

        # approved by
        line_temp_cell_number, line_product_line_char, line_product_line_counter = self._get_next_column(
            temp_line_temp_cell_number, step=8)
        CELLS[line_temp_cell_number] = {"content": "Approved by"}
        line_temp_cell_number, line_product_line_char, line_product_line_counter = self._get_next_row(
            line_temp_cell_number, step=2)
        CELLS[line_temp_cell_number] = {"content": "Name : "}
        CELLS[self._get_next_column(line_temp_cell_number, step=1)[0]] = {'content': '-'}
        line_temp_cell_number, line_product_line_char, line_product_line_counter = self._get_next_row(
            line_temp_cell_number, step=2)
        CELLS[line_temp_cell_number] = {"content": "Positions : "}
        CELLS[self._get_next_column(line_temp_cell_number, step=1)[0]] = {'content': '-'}
        return data
