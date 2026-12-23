from odoo import models
import textwrap
import re


class ReportHeader(models.Model):
    _name = "report.header"
    _description = "Report Header"

    def _split_sales_person_lines(self, value, max_line_length=12):
        if not value:
            return ['', '']

        text = re.sub(r'\s+', ' ', str(value)).strip()
        if not text:
            return ['', '']

        words = text.split()
        if len(text) <= max_line_length or len(words) <= 1:
            return [text, '']

        best_split = None
        best_score = None

        for split_index in range(1, len(words)):
            first_line = ' '.join(words[:split_index]).strip()
            second_line = ' '.join(words[split_index:]).strip()
            score = (
                max(len(first_line), len(second_line)),
                abs(len(first_line) - len(second_line)),
            )
            if best_score is None or score < best_score:
                best_score = score
                best_split = [first_line, second_line]

        return best_split or [text, '']

    def _limit_reason_lines(self, reason, max_lines=3, wrap_width=30):

        if not reason:
            return []

        reason = str(reason)
        reason = reason.replace('\r\n', '\n').replace('\r', '\n')

        parts = [line.strip() for line in reason.split('\n') if line.strip()]
        full_reason = ' '.join(parts)

        full_reason = re.sub(r'\s+', ' ', full_reason).strip()

        wrapped = textwrap.wrap(
            full_reason,
            width=wrap_width,
            break_long_words=False,
            break_on_hyphens=False,
        )

        return wrapped[:max_lines]

    def _limit_address_lines(self, address, max_lines=4, wrap_width=60):
        if not address:
            return ''
        address = str(address)

        # Normalize
        address = address.replace('\r\n', '\n').replace('\r', '\n')

        # Clean lines
        parts = [l.strip() for l in address.split('\n') if l.strip()]
        full_address = ' '.join(parts)

        # Fix missing spaces
        full_address = re.sub(r'([a-zA-Z])([A-Z])', r'\1 \2', full_address)
        full_address = re.sub(r'\s+', ' ', full_address).strip()

        # Wrap safely
        wrapped = textwrap.wrap(
            full_address,
            width=wrap_width,
            break_long_words=False,
            break_on_hyphens=False
        )

        wrapped = [l for l in wrapped if l.strip()]

        return wrapped[:max_lines]

    def _limit_header_address_values(self, result):
        max_lines = result.get('address_max_lines', 4)
        for column_name in ('left_col', 'right_col'):
            for item in result.get(column_name, []):
                label = (item.get('label') or '').lower()
                if 'address' in label:
                    item['value'] = self._limit_address_lines(item.get('value'), max_lines=max_lines)
        return result

    def _prepare_left_sales_person_values(self, result):
        for item in result.get('left_col', []):
            normalized_label = ' '.join((item.get('label') or '').lower().split())
            if normalized_label in ('sales person', 'salesperson'):
                item['value'] = self._split_sales_person_lines(item.get('value'))
        return result

    def _expand_sales_person_rows(self, result):
        expanded_items = []
        for item in result.get('right_col', []):
            normalized_label = ' '.join((item.get('label') or '').lower().split())
            if normalized_label in ('sales person', 'salesperson'):
                value_lines = self._split_sales_person_lines(item.get('value'))
                expanded_items.append({
                    'label': item.get('label', ''),
                    'value': value_lines[0] if value_lines else '',
                })
                expanded_items.append({
                    'label': '',
                    'value': value_lines[1] if len(value_lines) > 1 else '',
                })
            else:
                expanded_items.append(item)
        result['right_col'] = expanded_items
        return result

    def get_datas(self, record, report_name=None):
        titles = {
            # sale
            'custom_report_qweb.report_t_sale_quotation_report_details': 'SALES QUOTATION',
            'custom_report_qweb.report_sale_quotation_report_details': 'SALES QUOTATION',
            'custom_report_qweb.report_sale_confirmation_without_tax_report_details': 'SALES ORDER',
            'custom_report_qweb.report_sale_confirmation_report_details': 'SALES ORDER',

            # shipping note
            'custom_report_qweb.shipping_tax_template_static': 'SHIPPING NOTE',
            'custom_report_qweb.shipping_notax_template_static': 'SHIPPING NOTE',
            'custom_report_qweb.report_shipping_order': 'SHIPPING NOTE',
            'custom_report_qweb.report_shipping_order_without_tax': 'SHIPPING NOTE',

            # inventory
            'custom_report_qweb.report_delivery_order_report_details': {
                'company_name': '',
                'title': 'DELIVERY ORDER',
                'address_max_lines': 4,
                'address_min_lines': 4,
            },
            'custom_report_qweb.report_delivery_order_non_tax_report_details': {
                'company_name': '',
                'title': 'DELIVERY ORDER',
                'address_max_lines': 4,
                'address_min_lines': 4,
            },
            'custom_report_qweb.report_good_receipt_report_details':
                {
                    'company_name': 'MOTTAMA TRADING COMPANY LIMITED',
                    'title': 'GOODS RECEIVED VOUCHER'},
            'custom_report_qweb.report_internal_transfer_report':
                {
                    'company_name': 'MOTTAMA TRADING COMPANY LIMITED',
                    'title': ' STOCK OUT VOUCHER'},
            'custom_report_qweb.report_material_usage':
                {
                    'company_name': 'MOTTAMA TRADING COMPANY LIMITED',
                    'title': ' STOCK OUT VOUCHER'},

            # invoice
            'custom_report_qweb.report_sale_invoice_with_tax': 'SALES INVOICE',
            'custom_report_qweb.report_sale_invoice_without_tax': 'SALES INVOICE',
            'custom_report_qweb.report_vendor_bill': 'VENDOR BILL',
            'custom_report_qweb.report_credit_note_with_tax': 'CREDIT NOTE',
            'custom_report_qweb.report_credit_note_without_tax': 'CREDIT NOTE',
            'custom_report_qweb.report_debit_note_with_tax': 'DEBIT NOTE',
            'custom_report_qweb.report_debit_note_without_tax': 'DEBIT NOTE',
            'custom_report_qweb.report_delivery_order_return_details':
                {
                    'company_name': 'MOTTAMA TRADING COMPANY LIMITED',
                    'title': ' SALE RETURN VOUCHER'},
            'custom_report_qweb.report_purchase_return_voucher_details':
                {
                    'company_name': 'MOTTAMA TRADING COMPANY LIMITED',
                    'title': ' PURCHASE RETURN VOUCHER'}
            ,

            # material requisition
            'custom_report_qweb.report_material_requisition_template': {
                'company_name': 'MOTTAMA TRADING COMPANY LIMITED',
                'mm_title': '',
                'title': 'MATERIAL REQUISITION FORM',
            },
            'custom_report_qweb.report_material_inquiry_template': {
                'company_name': '',
                'title': 'INQUIRY',
            },

            # purchase
            'custom_report_qweb.report_purchase_report_template': {
                'company_name': 'MOTTAMA TRADING COMPANY LIMITED',
                'title': 'PURCHASE REQUISITION FORM',
            },
            'custom_report_qweb.report_purchase_requisition_report_details': {
                'company_name': 'MOTTAMA TRADING COMPANY LIMITED',
                'title': 'REQUEST FOR QUOTATION',
                'address_max_lines': 3,
                'address_min_lines': 3,
            },
            'custom_report_qweb.report_purchase_quotation_document': {
                'company_name': 'MOTTAMA TRADING COMPANY LIMITED',
                'title': 'QUOTATION',
                'address_max_lines': 3,
                'address_min_lines': 3,
            },
            'custom_report_qweb.report_purchase_order_document': {
                'company_name': '',
                'title': 'PURCHASE ORDER',
                'address_max_lines': 3,
                'address_min_lines': 3,
            },
        }

        # safe default return
        result = {
            'title': '',
            'company_name': '',
            'mm_title': '',
            'left_col': [],
            'right_col': [],
            'user': self.env.user,
            'address_max_lines': 4,
            'address_min_lines': 4,
        }

        val = titles.get(report_name)

        if isinstance(val, dict):
            result.update(val)
        elif isinstance(val, str):
            result['title'] = val

        # logo_address layout
        if report_name == 'custom_report_qweb.report_sale_confirmation_report_details':
            result['left_col'] = [
                {'label': 'Customer Code', 'value': getattr(record.partner_id, 'code', '')},
                {'label': 'Customer Name', 'value': getattr(record.partner_id, 'name', '')},
                {'label': 'Address', 'value': getattr(record, 'delivery_address', '')},

            ]
            result['right_col'] = [
                {'label': 'Sale Order No', 'value': getattr(record, 'name', '')},
                {'label': 'Order Date', 'value': record.date_order.strftime('%d/%m/%Y') if record.date_order else ''},
                {'label': 'Customer Ref No.', 'value': getattr(record, 'client_order_ref', '')},
                {'label': 'Tax Reg No', 'value': ''},
                {'label': 'Sales Person', 'value': getattr(record.employee_id, 'name', '')},
            ]
        if report_name == 'custom_report_qweb.report_sale_quotation_report_details':
            result['left_col'] = [
                {'label': 'To', 'value': getattr(record.partner_id, 'name', '')},
                {'label': 'Address', 'value': getattr(record, 'delivery_address', '')},
                {
                    'label': 'Tel',
                    'value': ', '.join(filter(None, [
                        record.partner_id.phone if record.partner_id else None,
                        record.partner_id.mobile if record.partner_id else None,
                    ])),
                }

            ]
            result['right_col'] = [
                {'label': 'Quotation No', 'value': getattr(record, 'name', '')},
                {'label': 'Date', 'value': record.date_order.strftime('%d/%m/%Y') if record.date_order else ''},

            ]
        if report_name == 'custom_report_qweb.shipping_tax_template_static':
            result['left_col'] = [
                {'label': 'Customer Code', 'value': getattr(record.partner_id, 'code', '')},
                {'label': 'Customer Name', 'value': getattr(record.partner_id, 'name', '')},
                {'label': 'Address', 'value': getattr(record, 'delivery_address', '')},
                {'label': 'Reserves', 'value': record.get_reserves() or ''},
            ]
            result['right_col'] = [
                {'label': 'Shipping No', 'value': getattr(record, 'name', '')},
                {'label': 'Shipping Date', 'value': record.date.strftime('%d/%m/%Y') if record.date else ''},
                {'label': 'Sales Orders No', 'value': getattr(record.sale_order_id, 'name', '')},

            ]
        if report_name == 'custom_report_qweb.report_t_sale_quotation_report_details':
            result['left_col'] = [
                {'label': 'To', 'value': getattr(record.partner_id, 'name', '')},
                {'label': 'Address', 'value': getattr(record, 'delivery_address', '')},
                {
                    'label': 'Tel',
                    'value': ', '.join(filter(None, [
                        record.partner_id.phone if record.partner_id else None,
                        record.partner_id.mobile if record.partner_id else None,
                    ])),
                }

            ]
            result['right_col'] = [
                {'label': 'Quotation No', 'value': getattr(record, 'name', '')},
                {'label': 'Date', 'value': record.date_order.strftime('%d/%m/%Y') if record.date_order else ''},

            ]

        if report_name == 'custom_report_qweb.report_sale_confirmation_without_tax_report_details':
            result['left_col'] = [
                {'label': 'Customer Code', 'value': getattr(record.partner_id, 'code', '')},
                {'label': 'Customer Name', 'value': getattr(record.partner_id, 'name', '')},
                {'label': 'Address', 'value': getattr(record, 'delivery_address', '')},
            ]
            result['right_col'] = [
                {'label': 'Sale Order No', 'value': getattr(record, 'name', '')},
                {'label': 'Order Date', 'value': record.date_order.strftime('%d/%m/%Y') if record.date_order else ''},
                {'label': 'Customer Ref No.', 'value': getattr(record, 'client_order_ref', '')},
                {'label': 'Sales Person', 'value': getattr(record.employee_id, 'name', '')},

            ]
        if report_name == 'custom_report_qweb.shipping_notax_template_static':
            result['left_col'] = [
                {'label': 'Customer Code', 'value': getattr(record.partner_id, 'code', '')},
                {'label': 'Customer Name', 'value': getattr(record.partner_id, 'name', '')},
                {'label': 'Address', 'value': getattr(record, 'delivery_address', '')},
                {'label': 'Reserves', 'value': record.get_reserves() or ''},
            ]
            result['right_col'] = [
                {'label': 'Shipping No', 'value': getattr(record, 'name', '')},
                {'label': 'Shipping Date', 'value': record.date.strftime('%d/%m/%Y') if record.date else ''},
                {'label': 'Sales Orders No', 'value': getattr(record.sale_order_id, 'name', '')},

            ]
        if report_name == 'custom_report_qweb.report_delivery_order_report_details':
            shipping_no = ''
            sale_order_no = ''

            origin = getattr(record, 'origin', '')
            if origin:
                parts = origin.split(',')
                shipping_no = parts[0].strip() if len(parts) > 0 else ''
                sale_order_no = parts[1].strip() if len(parts) > 1 else ''

            result['left_col'] = [
                {'label': 'Customer Code', 'value': getattr(record.partner_id, 'code', '')},
                {'label': 'Customer Name', 'value': getattr(record.partner_id, 'name', '')},
                {'label': 'Address', 'value': getattr(record, 'delivery_address', '')},
            ]

            result['right_col'] = [
                {'label': 'Delivery Date',
                 'value': record.scheduled_date.strftime('%d/%m/%Y') if record.scheduled_date else ''},
                {'label': 'Delivery Order No.', 'value': getattr(record, 'name', '')},
                {'label': 'Sale Order No.', 'value': sale_order_no},
                {'label': 'Shipping Note No.', 'value': shipping_no},
            ]

        if report_name == 'custom_report_qweb.report_delivery_order_non_tax_report_details':
            shipping_no = ''
            sale_order_no = ''

            origin = getattr(record, 'origin', '')
            if origin:
                parts = origin.split(',')
                shipping_no = parts[0].strip() if len(parts) > 0 else ''
                sale_order_no = parts[1].strip() if len(parts) > 1 else ''

            result['left_col'] = [
                {'label': 'Customer Code', 'value': getattr(record.partner_id, 'code', '')},
                {'label': 'Customer Name', 'value': getattr(record.partner_id, 'name', '')},
                {'label': 'Address', 'value': getattr(record, 'delivery_address', '')},
            ]

            result['right_col'] = [
                {'label': 'Delivery Date',
                 'value': record.scheduled_date.strftime('%d/%m/%Y') if record.date_done else ''},
                {'label': 'Delivery Order No.', 'value': getattr(record, 'name', '')},
                {'label': 'Sale Order No.', 'value': sale_order_no},
                {'label': 'Shipping Note No.', 'value': shipping_no},
            ]
        if report_name == 'custom_report_qweb.report_good_receipt_report_details':
            reference = ''
            purchase_order_no = ''

            origin = getattr(record, 'origin', '')
            if origin:
                parts = origin.split(',')
                reference = parts[0].strip() if len(parts) > 0 else ''
                purchase_order_no = parts[1].strip() if len(parts) > 1 else ''

            order = self.env['purchase.order'].search([
                ('name', '=', purchase_order_no),
            ], limit=1)
            purchase_request = order.purchase_requests

            result['left_col'] = [
                {'label': 'Supplier Code', 'value': getattr(record.partner_id, 'code', '')},
                {'label': 'Supplier  Name', 'value': getattr(record.partner_id, 'name', '')},
                {'label': 'Plant', 'value': getattr(record.location_dest_id, 'complete_name', '')},
            ]

            result['right_col'] = [
                {'label': 'GRN Date',
                 'value': record.scheduled_date.strftime('%d/%m/%Y') if record.scheduled_date else ''},
                {'label': 'Voucher No.', 'value': getattr(record, 'name', '')},
                {'label': 'Reference', 'value': f"{reference} , {purchase_request}"},
                {'label': 'Purchase Order No.', 'value': purchase_order_no},

            ]
        if report_name == 'custom_report_qweb.report_delivery_order_return_details':
            import re
            reference = ''
            invoice_numbers = ''

            origin = getattr(record, 'origin', '')
            if origin:
                parts = origin.split(',')
                reference = parts[0].strip() if len(parts) > 0 else ''
                # purchase_order_no = parts[1].strip() if len(parts) > 1 else ''
            invoice_set = set()

            def get_invoice_number(sale_order):
                if not sale_order or not sale_order.invoice_ids:
                    return None
                customer_invoices = sale_order.invoice_ids.filtered(
                    lambda inv: inv.move_type == 'out_invoice'
                )
                if not customer_invoices:
                    return None
                posted = customer_invoices.filtered(lambda inv: inv.state == 'posted')
                if posted:
                    return posted[0].name
                return customer_invoices[0].name

            if origin:
                do_names = re.findall(r'DO\d+', origin)
                for do_name in do_names:
                    original_do = self.env['stock.picking'].search([
                        ('name', '=', do_name),
                        ('picking_type_code', '=', 'outgoing')
                    ], limit=1)
                    if original_do and original_do.sale_id:
                        inv_no = get_invoice_number(original_do.sale_id)
                        if inv_no:
                            invoice_set.add(inv_no)

            if not invoice_set and record.group_id and record.group_id.sale_id:
                inv_no = get_invoice_number(record.group_id.sale_id)
                if inv_no:
                    invoice_set.add(inv_no)

            invoice_numbers = ', '.join(sorted(invoice_set)) if invoice_set else ''

            result['left_col'] = [
                {'label': 'Customer Code', 'value': getattr(record.partner_id, 'code', '')},
                {'label': 'Customer  Name', 'value': getattr(record.partner_id, 'name', '')},
            ]

            result['right_col'] = [
                {'label': 'Return Date', 'value': record.date_done.strftime('%d/%m/%Y') if record.date_done else ''},
                {'label': 'Voucher No.', 'value': getattr(record, 'name', '')},
                {'label': 'DO NO Reference', 'value': reference},
                {'label': 'Invoice No.', 'value': invoice_numbers},

            ]
        if report_name == 'custom_report_qweb.report_purchase_return_voucher_details':
            import re

            reference = ''
            purchase_order_no = ''
            invoice_numbers = ''
            invoice_set = set()

            def get_vendor_bill_number(purchase_order):
                if not purchase_order:
                    return None

                vendor_bills = purchase_order.invoice_ids.filtered(
                    lambda inv: inv.move_type == 'in_invoice'
                )

                if not vendor_bills:
                    return None

                posted = vendor_bills.filtered(lambda inv: inv.state == 'posted')
                if posted:
                    return posted[0].name

                return vendor_bills[0].name

            origin = getattr(record, 'origin', '')

            if origin:
                grn_names = re.findall(r'GRN\d+', origin)

                if grn_names:
                    reference = origin

                    for grn_name in grn_names:
                        original_grn = self.env['stock.picking'].search([
                            ('name', '=', grn_name)
                        ], limit=1)

                        if original_grn and original_grn.purchase_id:
                            purchase_order_no = original_grn.purchase_id.name

                            bill_no = get_vendor_bill_number(
                                original_grn.purchase_id
                            )
                            if bill_no:
                                invoice_set.add(bill_no)

                else:
                    parts = origin.split(',')
                    reference = parts[0].strip() if len(parts) > 0 else ''
                    purchase_order_no = parts[1].strip() if len(parts) > 1 else ''

            if getattr(record, 'purchase_id', False):
                if not purchase_order_no:
                    purchase_order_no = record.purchase_id.name

                if not invoice_set:
                    bill_no = get_vendor_bill_number(record.purchase_id)
                    if bill_no:
                        invoice_set.add(bill_no)

            invoice_numbers = ', '.join(sorted(invoice_set)) if invoice_set else ''

            result['left_col'] = [
                {
                    'label': 'Supplier Code',
                    'value': getattr(record.partner_id, 'code', '')
                },
                {
                    'label': 'Supplier Name',
                    'value': getattr(record.partner_id, 'name', '')
                },
            ]

            if record.date_done:
                return_date = record.date_done.strftime('%d/%m/%Y')
            elif getattr(record, 'scheduled_date', False):
                return_date = record.scheduled_date.strftime('%d/%m/%Y')
            else:
                return_date = ''

            result['right_col'] = [
                {
                    'label': 'Return Date',
                    'value': return_date
                },
                {
                    'label': 'Voucher No.',
                    'value': getattr(record, 'name', '')
                },
                {
                    'label': 'PO No.Reference',
                    'value': purchase_order_no
                },
                {
                    'label': 'GRN No. Reference',
                    'value': reference
                },
                {
                    'label': 'Invoice No.',
                    'value': invoice_numbers
                },
            ]
        if report_name == 'custom_report_qweb.report_vendor_bill':
            po_names = record.invoice_line_ids.mapped('purchase_line_id.order_id.name')
            result['left_col'] = [
                {'label': 'Supplier Code', 'value': getattr(record.partner_id, 'code', '')},
                {'label': 'Supplier Name', 'value': getattr(record.partner_id, 'name', '')},
                {'label': 'Bill Reference ', 'value': getattr(record, 'ref', '')},
                {'label': 'Order Type', 'value': getattr(record.order_type_id, 'name', '')},
            ]
            result['right_col'] = [
                {'label': 'Bill No.', 'value': getattr(record, 'name', '')},
                {
                    'label': 'Purchase Order No',
                    'value': ', '.join(po_names) if po_names else ''
                },
                {'label': 'Bill Date',
                 'value': record.invoice_date.strftime('%d/%m/%Y') if record.invoice_date else ''},
                {'label': 'Due Date',
                 'value': record.invoice_date_due.strftime('%d/%m/%Y') if record.invoice_date_due else ''},
                {'label': 'Currency', 'value': getattr(record.currency_id, 'name', '')},

            ]
        if report_name == 'custom_report_qweb.report_debit_note_with_tax':
            po_names = record.invoice_line_ids.mapped('purchase_line_id.order_id.name')
            bill_no = ''

            if po_names:
                bills = self.env['account.move'].search([
                    ('move_type', '=', 'in_invoice'),  # Vendor Bills
                    ('invoice_origin', 'in', po_names),
                    ('state', '!=', 'cancel'),
                ])

                bill_no = ', '.join(bills.mapped('name'))

            result['left_col'] = [
                {'label': 'Supplier Code', 'value': getattr(record.partner_id, 'code', '')},
                {'label': 'Supplier Name', 'value': getattr(record.partner_id, 'name', '')},
                {'label': 'Bill Reference ', 'value': getattr(record, 'ref', '')},
                {'label': 'Order Type', 'value': getattr(record.order_type_id, 'name', '')},
            ]
            result['right_col'] = [
                {'label': 'Bill Date',
                 'value': record.invoice_date.strftime('%d/%m/%Y') if record.invoice_date else ''},
                {'label': 'Bill No.', 'value': getattr(record, 'name', '')},
                {
                    'label': 'Purchase Order No.',
                    'value': ', '.join(po_names) if po_names else ''
                },
                {
                    'label': 'Supplier Invoice No.',
                    'value': bill_no,
                },
                {'label': 'Due Date',
                 'value': record.invoice_date_due.strftime('%d/%m/%Y') if record.invoice_date_due else ''},
                {'label': 'Currency', 'value': getattr(record.currency_id, 'name', '')},

            ]

        if report_name == 'custom_report_qweb.report_debit_note_without_tax':
            po_names = record.invoice_line_ids.mapped('purchase_line_id.order_id.name')
            bill_no = ''

            if po_names:
                bills = self.env['account.move'].search([
                    ('move_type', '=', 'in_invoice'),  # Vendor Bills
                    ('invoice_origin', 'in', po_names),
                    ('state', '!=', 'cancel'),
                ])

                bill_no = ', '.join(bills.mapped('name'))

            result['left_col'] = [
                {'label': 'Supplier Code', 'value': getattr(record.partner_id, 'code', '')},
                {'label': 'Supplier Name', 'value': getattr(record.partner_id, 'name', '')},
                {'label': 'Bill Reference ', 'value': getattr(record, 'ref', '')},
                {'label': 'Order Type', 'value': getattr(record.order_type_id, 'name', '')},
            ]
            result['right_col'] = [
                {'label': 'Bill Date',
                 'value': record.invoice_date.strftime('%d/%m/%Y') if record.invoice_date else ''},
                {'label': 'Bill No.', 'value': getattr(record, 'name', '')},
                {
                    'label': 'Purchase Order No.',
                    'value': ', '.join(po_names) if po_names else ''
                },
                {
                    'label': 'Supplier Invoice No.',
                    'value': bill_no,
                },
                {'label': 'Due Date',
                 'value': record.invoice_date_due.strftime('%d/%m/%Y') if record.invoice_date_due else ''},
                {'label': 'Currency', 'value': getattr(record.currency_id, 'name', '')},

            ]

        if report_name == 'custom_report_qweb.report_sale_invoice_without_tax':
            customer_orders = record.invoice_line_ids.mapped(
                'sale_line_ids.order_id.parent_sale_order_id.name'
            )
            sale_orders = record.invoice_line_ids.mapped('sale_line_ids.order_id')
            order_refs = ', '.join(sale_orders.mapped('name'))
            result['left_col'] = [
                {'label': 'Customer Code', 'value': getattr(record.partner_id, 'code', '')},
                {'label': 'Customer Name', 'value': getattr(record.partner_id, 'name', '')},
                {'label': 'Address', 'value': getattr(record, 'delivery_address', '')},
            ]
            result['right_col'] = [
                {'label': 'Invoice No', 'value': getattr(record, 'name', '')},
                {'label': 'Date', 'value': record.date.strftime('%d/%m/%Y') if record.date else ''},
                # {'label': 'Order Ref No', 'value': order_refs},,
                # {
                #     'label': 'Customer Order No',
                #     'value': ', '.join(customer_orders) if customer_orders else ''
                # },
                {'label': 'Payment Term', 'value': getattr(record.invoice_payment_term_id, 'name', '')},
                {'label': 'Sales Person', 'value': getattr(record.employee_id, 'name', '')},

            ]
        if report_name == 'custom_report_qweb.report_sale_invoice_with_tax':
            customer_orders = record.invoice_line_ids.mapped(
                'sale_line_ids.order_id.parent_sale_order_id.name'
            )
            sale_orders = record.invoice_line_ids.mapped('sale_line_ids.order_id')
            order_refs = ', '.join(sale_orders.mapped('name'))
            result['left_col'] = [
                {'label': 'Customer Code', 'value': getattr(record.partner_id, 'code', '')},
                {'label': 'Customer Name', 'value': getattr(record.partner_id, 'name', '')},
                {'label': 'Address', 'value': getattr(record, 'delivery_address', '')},
            ]
            result['right_col'] = [
                {'label': 'Invoice No', 'value': getattr(record, 'name', '')},
                {'label': 'Date', 'value': record.date.strftime('%d/%m/%Y') if record.date else ''},
                # {'label': 'Order Ref No', 'value': order_refs},
                # {
                #     'label': 'Customer Order No',
                #     'value': ', '.join(customer_orders) if customer_orders else ''
                # },
                {'label': 'Payment Term', 'value': getattr(record.invoice_payment_term_id, 'name', '')},
                {'label': 'Sales Person', 'value': getattr(record.employee_id, 'name', '')},

            ]
        if report_name == 'custom_report_qweb.report_credit_note_with_tax':
            customer_orders = record.invoice_line_ids.mapped(
                'sale_line_ids.order_id.parent_sale_order_id.name'
            )
            sale_orders = record.invoice_line_ids.mapped('sale_line_ids.order_id')
            order_refs = ', '.join(sale_orders.mapped('name'))
            invoice_number = ''
            return_sale_order = ''
            if sale_orders:
                sale_return_ids = self.env['stock.sale.return'].search([
                    ('so_id', 'in', sale_orders.ids)
                ])

                return_sale_order = ', '.join(sale_return_ids.mapped('name'))

            picking = record.stock_picking_id
            if picking:
                sale_orders = picking.move_ids_without_package.mapped(
                    'sale_line_id.order_id'
                )
                if sale_orders:
                    invoices = self.env['account.move'].search([
                        ('invoice_origin', 'in', sale_orders.mapped('name')),
                        ('move_type', '=', 'out_invoice'),
                        ('state', '!=', 'cancel')
                    ])
                    invoice_number = ', '.join(invoices.mapped('name'))

            result['left_col'] = [
                {'label': 'Customer Code', 'value': getattr(record.partner_id, 'code', '')},
                {'label': 'Customer Name', 'value': getattr(record.partner_id, 'name', '')},
                {'label': 'Address', 'value': getattr(record, 'delivery_address', '')},
            ]
            result['right_col'] = [
                {'label': 'Credit Note No', 'value': getattr(record, 'name', '')},
                {'label': 'Date', 'value': record.date.strftime('%d/%m/%Y') if record.date else ''},
                # {'label': 'Order Ref No', 'value': return_sale_order},
                {
                    'label': 'Sales Invoice',
                    'value': invoice_number,
                },
                {'label': 'Sales Person', 'value': getattr(record.employee_id, 'name', '')},
                # {'label': 'Payment Term', 'value': getattr(record.invoice_payment_term_id, 'name', '')},

            ]

        if report_name == 'custom_report_qweb.report_credit_note_without_tax':
            customer_orders = record.invoice_line_ids.mapped(
                'sale_line_ids.order_id.parent_sale_order_id.name'
            )
            sale_orders = record.invoice_line_ids.mapped('sale_line_ids.order_id')
            order_refs = ', '.join(sale_orders.mapped('name'))
            return_sale_order = ''
            if sale_orders:
                sale_return_ids = self.env['stock.sale.return'].search([
                    ('so_id', 'in', sale_orders.ids)
                ])

                return_sale_order = ', '.join(sale_return_ids.mapped('name'))
            invoice_number = ''
            picking = record.stock_picking_id
            if picking:
                sale_orders = picking.move_ids_without_package.mapped(
                    'sale_line_id.order_id'
                )
                if sale_orders:
                    invoices = self.env['account.move'].search([
                        ('invoice_origin', 'in', sale_orders.mapped('name')),
                        ('move_type', '=', 'out_invoice'),
                        ('state', '!=', 'cancel')
                    ])
                    invoice_number = ', '.join(invoices.mapped('name'))

            result['left_col'] = [
                {'label': 'Customer Code', 'value': getattr(record.partner_id, 'code', '')},
                {'label': 'Customer Name', 'value': getattr(record.partner_id, 'name', '')},
                {'label': 'Address', 'value': getattr(record, 'delivery_address', '')},
            ]
            result['right_col'] = [
                {'label': 'Credit Note No', 'value': getattr(record, 'name', '')},
                {'label': 'Date', 'value': record.date.strftime('%d/%m/%Y') if record.date else ''},
                # {'label': 'Order Ref No', 'value': return_sale_order},
                {
                    'label': 'Sales Invoice',
                    'value': invoice_number,
                },
                {'label': 'Sales Person', 'value': getattr(record.employee_id, 'name', '')},
                # {'label': 'Payment Term', 'value': getattr(record.invoice_payment_term_id, 'name', '')},

            ]

        if report_name == 'custom_report_qweb.report_purchase_requisition_report_details':
            partner = record.vendor_id

            # Build address safely
            address = ' '.join(filter(None, [
                partner.street,
                partner.street2,
                partner.city,
                partner.state_id.name if partner.state_id else None,
                partner.country_id.name if partner.country_id else None,
            ]))

            result['left_col'] = [
                {'label': 'Supplier Name', 'value': partner.name or ''},
                {'label': 'Address', 'value': address},
                {'label': 'Contact Person', 'value': record.get_contact_person() or ''},
                {'label': 'Phone No.', 'value': partner.phone or ''},
                {'label': 'Email', 'value': partner.email or ''},
                {'label': 'Fax No.', 'value': partner.fax or ''},
            ]

            result['right_col'] = [
                {
                    'label': 'Date',
                    'value': record.quotation_date.strftime('%d/%m/%Y')
                    if record.quotation_date else ''
                },
                {'label': 'RFQ No.', 'value': record.name or ''},
                {'label': 'PR No.', 'value': record.get_pr() or ''},
                {'label': 'Currency', 'value': record.currency_id.name or ''},
            ]
        if report_name == 'custom_report_qweb.report_purchase_quotation_document':
            partner = getattr(record, 'partner_id', None)

            result['left_col'] = [
                {'label': 'Supplier Code', 'value': getattr(partner, 'code', '') if partner else ''},
                {'label': 'Supplier Name', 'value': getattr(partner, 'name', '') if partner else ''},
                {'label': 'Address', 'value': (
                        (partner.street or '') + ' ' +
                        (partner.street2 or '') + ' ' +
                        (partner.city or '') + ' ' +
                        (partner.state_id.name if partner.state_id else '') + ' ' +
                        (partner.country_id.name if partner.country_id else '')
                ) if partner else ''},
                {'label': 'Contact Person', 'value': record.get_contact_person() or ''},
                {'label': 'Phone No.', 'value': getattr(partner, 'phone', '') if partner else ''},
                {'label': 'Email', 'value': getattr(partner, 'email', '') if partner else ''},
                {'label': 'Fax No.', 'value': getattr(partner, 'fax', '') if partner else ''}
            ]

            result['right_col'] = [
                {'label': 'Quotation Date',
                 'value': record.date_order.strftime('%d/%m/%Y') if record.date_order else ''},
                {'label': 'Quotation No.', 'value': getattr(record, 'quotation_name', '')},
                {'label': 'PR No.', 'value': getattr(record, 'purchase_requests', '')},
                {'label': 'Reference No.', 'value': getattr(record, 'reference_no', '')},
                {'label': 'Reference Date', 'value': getattr(record, 'reference_date', '')},
                # {'label': 'Remark',
                #  'value': getattr(record.requisition_id, 'name', '') if record.requisition_id else ''},
                {'label': 'Currency', 'value': getattr(record.currency_id, 'name', '') if record.currency_id else ''},
                {'label': 'RFQ No.', 'value': getattr(record.requisition_id, 'name', '')},
                {'label': 'Comparison No.', 'value': getattr(record, 'psc_no', '')}
            ]
        if report_name == 'custom_report_qweb.report_purchase_order_document':
            partner = getattr(record, 'partner_id', None)

            result['left_col'] = [
                {'label': 'Supplier Code', 'value': getattr(partner, 'code', '') if partner else ''},
                {'label': 'Supplier Name', 'value': getattr(partner, 'name', '') if partner else ''},
                {'label': 'Address', 'value': (
                        (partner.street or '') + ' ' +
                        (partner.street2 or '') + ' ' +
                        (partner.city or '') + ' ' +
                        (partner.state_id.name if partner.state_id else '') + ' ' +
                        (partner.country_id.name if partner.country_id else '')
                ) if partner else ''},
                {'label': 'Contact Person', 'value': record.partner_ref or ''},
                {'label': 'Phone No.', 'value': getattr(partner, 'phone', '') if partner else ''},
                {'label': 'Email', 'value': getattr(partner, 'email', '') if partner else ''},
                {'label': 'Fax No.', 'value': getattr(partner, 'fax', '') if partner else ''}
            ]

            result['right_col'] = [
                {'label': 'Purchase Order Date',
                 'value': record.date_order.strftime('%d/%m/%Y') if record.date_order else ''},
                {'label': 'Purchase Order No.', 'value': getattr(record, 'name', '')},
                {'label': 'PR No.', 'value': getattr(record, 'purchase_requests', '')},
                {'label': 'Reference No.', 'value': getattr(record, 'reference_no', '')},
                {'label': 'Reference Date',
                 'value': record.reference_date.strftime('%d/%m/%Y') if record.reference_date else ''},
                {'label': 'Currency', 'value': getattr(record.currency_id, 'name', '') if record.currency_id else ''},
                {'label': 'RFQ No.', 'value': getattr(record.requisition_id, 'name', '')},
                {'label': 'Comparison No.', 'value': getattr(record, 'psc_no', '')},

            ]
        if report_name == 'custom_report_qweb.report_material_inquiry_template':
            result['right_col'] = [
                {'label': 'Date', 'value': record.date.strftime('%d/%m/%Y') if record.date else ''},
                {'label': 'Inquiry No.', 'value': getattr(record, 'name', '')},
            ]
            result['left_col'] = []

        if report_name == 'custom_report_qweb.report_purchase_report_template':
            result['left_col'] = [
                {'label': 'Order Type', 'value': getattr(record.order_type, 'name', '')},
                {'label': 'Required Date',
                 'value': record.schedule_date.strftime('%d/%m/%Y') if getattr(record, 'schedule_date',
                                                                               False) else ''},
                {'label': 'MR ID', 'value': getattr(record, 'get_mr_ids', lambda: '')()},
            ]

            result['right_col'] = [
                {'label': 'Date', 'value': record.date.strftime('%d/%m/%Y') if getattr(record, 'date', False) else ''},
                {'label': 'PR No.', 'value': getattr(record, 'name', '')},
            ]
        if report_name == 'custom_report_qweb.report_material_requisition_template':
            result['right_col'] = [
                {
                    'label': 'Date',
                    'value': record.schedule_date.strftime('%d/%m/%Y') if getattr(record, 'schedule_date',
                                                                                  False) else ''
                },
                {
                    'label': 'MR ID',
                    'value': getattr(record, 'name', '')
                },
            ]

            result['left_col'] = [
                {'label': 'Order Type', 'value': getattr(record.order_type, 'name', '')},
                {'label': 'Required Date',
                 'value': record.required_date.strftime('%d/%m/%Y') if getattr(record, 'required_date', False) else ''},
                {'label': 'Request Person', 'value': getattr(record.employee_id, 'name', '')},
                {'label': 'Purchase Request', 'value': getattr(record.purchase_request_id, 'name', '')},
                {'label': 'Request Type', 'value': getattr(record.request_type_id, 'name', '')},
                {'label': 'Reserves', 'value': record.get_reserves() if hasattr(record, 'get_reserves') else ''},
            ]
        if report_name == 'custom_report_qweb.report_internal_transfer_report':
            result['left_col'] = [
                {'label': 'From Plant', 'value': record.location_id.complete_name if record.location_id else ''},
                {'label': 'To Plant',
                 'value': record.location_dest_id.complete_name if record.location_dest_id else ''},
                {
                    'label': 'Reason',
                    'value': self._limit_reason_lines(getattr(record.mr_id, 'reason', ''), max_lines=3, wrap_width=30,
                                                      ),
                },
            ]

            result['right_col'] = [
                {'label': 'Date', 'value': record.scheduled_date.strftime('%d/%m/%Y') if record.scheduled_date else ''},
                {'label': 'Voucher No.', 'value': getattr(record, 'name', '')},
            ]

        if report_name == 'custom_report_qweb.report_material_usage':
            result['left_col'] = [
                {'label': 'From Plant', 'value': record.location_id.complete_name if record.location_id else ''},
                {'label': 'To Plant', 'value': '-'},
                {
                    'label': 'Reason',
                    'value': self._limit_reason_lines(getattr(record.mr_id, 'reason', ''), max_lines=3, wrap_width=30,
                                                      ),
                },
            ]

            result['right_col'] = [
                {'label': 'Date', 'value': record.scheduled_date.strftime('%d/%m/%Y') if record.scheduled_date else ''},
                {'label': 'Voucher No.', 'value': getattr(record, 'name', '')},
            ]

        result = self._limit_header_address_values(result)
        result = self._prepare_left_sales_person_values(result)
        return self._expand_sales_person_rows(result)
