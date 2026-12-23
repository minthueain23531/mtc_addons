from odoo import models, fields, api
from odoo.exceptions import UserError
import base64
from io import BytesIO
import openpyxl


class StockMoveImportWizard(models.TransientModel):
    _name = 'stock.move.import.wizard'
    _description = 'Import Excel for Stock Move'

    file = fields.Binary(string="File", required=True)
    file_name = fields.Char(string="File Name")

    def action_import(self):
        """Process the uploaded Excel file and update the stock move."""
        if not self.file:
            raise UserError("Please upload a valid file.")
        # Decode the file and load workbook
        try:
            data = base64.b64decode(self.file)
            workbook = openpyxl.load_workbook(filename=BytesIO(data))
            sheet = workbook.active
        except Exception as e:
            raise UserError(f"Failed to process the file. Error: {str(e)}")

        # Extract headers
        headers = [cell.value for cell in sheet[1]]
        required_fields = ['Coil No', 'Product Description', 'Color', 'Size', 'Net Weight', 'Gross Weight', 'Length',
                           'M/TON', 'Qty', 'KGS/M', 'COIL']
        if not all(field in headers for field in required_fields):
            raise UserError(f"The Excel file must contain the following headers: {', '.join(required_fields)}")

        # Process rows
        stock_move_id = self.env.context.get('active_id')
        stock_move = self.env['stock.move'].browse(stock_move_id)
        if not stock_move:
            raise UserError("No stock move found in context.")

        field_map = {field: headers.index(field) for field in required_fields}
        for row in sheet.iter_rows(min_row=2, values_only=True):
            try:
                stock_move.write({
                    'coil_no': row[field_map['Coil No']],
                    'product_description': row[field_map['Product Description']],
                    'color': row[field_map['Color']],
                    'size': row[field_map['Size']],
                    'net_weight': float(row[field_map['Net Weight']]),
                    'gross_weight': float(row[field_map['Gross Weight']]),
                    'length': float(row[field_map['Length']]),
                    'm_ton': float(row[field_map['M/TON']]),
                    'qty': float(row[field_map['Qty']]),
                    'kgs_m': float(row[field_map['KGS/M']]),
                    'coil': float(row[field_map['COIL']]),
                })
            except Exception as e:
                raise UserError(f"Error processing row {row}: {str(e)}")

        return {'type': 'ir.actions.act_window_close'}
