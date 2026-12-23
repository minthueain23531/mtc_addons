from odoo import models, fields


class ReportFooter(models.Model):
    _name = "report.footer"
    _inherit = ["report.helper.mixin"]
    _description = "Report Footer Configuration"

    # def get_signature_config(self, record, report_name=None):
    #     """
    #     Returns signature configuration for different reports
    #     """
    #     hod_approved = record.get_action_user('Reviewed', 'HOD Approved')
    #     hod_user = hod_approved.get('user').name if hod_approved.get('user') else ''
    #     signature_configs = {
    #         'custom_report_qweb.report_material_requisition_template': {
    #             'show_signatures': True,
    #             'signature_label_en': 'Signature',
    #             'signature_label_mm': 'လက်မှတ်',
    #             'name_label_en': 'Name',
    #             'name_label_mm': 'နာမည်',
    #             'signature_line': '----------------',
    #             'sections': [
    #                 {
    #                     'label_en': 'Requested by',
    #                     'label_mm': 'ပစ္စည်းတောင်းခံသူ',
    #                     'name_field': 'create_uid.name',
    #                     'job_method': 'get_requester_job_name',
    #                 },
    #                 {
    #                     'label_en': 'HOD Approved by',
    #                     'label_mm': 'စစ်ဆေးသူ',
    #                     'name_field': 'employee_id.parent_id.name',
    #                     'job_method': 'hod_user',
    #                     'is_multiple': True,
    #                 },
    #                 {
    #                     'label_en': 'Checked by',
    #                     'label_mm': 'စစ်ဆေးသူ',
    #                     'name_field': 'employee_id.parent_id.name',
    #                     'job_method': 'employee_id.parent_id.job_id.name',
    #                     'is_multiple': True,
    #                 },
    #                 {
    #                     'label_en': 'Approved by',
    #                     'label_mm': 'စစ်ဆေးသူ',
    #                     'name_field': 'get_approval_users_info',
    #                     'job_method': '',
    #                     'is_multiple': True,
    #                 },
    #             ]
    #         },
    #
    #     }
    #
    #     return signature_configs.get(report_name, {'show_signatures': False, 'sections': []})
    #
    # def get_field_value(self, record, field_path):
    #     """
    #     Get nested field value using dot notation
    #     Supports:
    #     - field path (employee_id.parent_id.name)
    #     - method name (get_approval_users_info)
    #     """
    #     if not field_path or not record:
    #         return ''
    #
    #     # ✅ CASE 1: method
    #     if hasattr(record, field_path) and callable(getattr(record, field_path)):
    #         try:
    #             return getattr(record, field_path)() or ''
    #         except Exception:
    #             return ''
    #
    #     # ✅ CASE 2: field path
    #     try:
    #         fields = field_path.split('.')
    #         value = record
    #         for field in fields:
    #             value = getattr(value, field, False)
    #             if not value:
    #                 return ''
    #         return value
    #     except Exception:
    #         return ''
    #
    # def get_signature_display_data(self, record, config):
    #     """
    #     Prepare signature data for QWeb template without job roles
    #     Returns sections with name only
    #     """
    #     sections = config.get('sections', [])
    #     if not sections:
    #         return {'sections': [], 'num_sections': 0}
    #
    #     section_data = []
    #
    #     for section in sections:
    #         # Get name only
    #         name = self.get_field_value(record, section.get('name_field', ''))
    #
    #         section_data.append({
    #             'label_en': section.get('label_en', ''),
    #             'label_mm': section.get('label_mm', ''),
    #             'name': name,
    #         })
    #
    #     return {
    #         'sections': section_data,
    #         'num_sections': len(section_data),
    #         'signature_label_en': config.get('signature_label_en', 'Signature'),
    #         'signature_label_mm': config.get('signature_label_mm', 'လက်မှတ်'),
    #         'name_label_en': config.get('name_label_en', 'Name'),
    #         'name_label_mm': config.get('name_label_mm', 'နာမည်'),
    #         'signature_line': config.get('signature_line', '----------------'),
    #     }

    def get_create_user(self, doc):
        if not doc:
            return ''
        return doc.create_uid.name if doc.create_uid else ''

    def get_create_date(self, doc):
        return doc.create_date.strftime('%d/%m/%Y') if doc and doc.create_date else ''

    def _get_user_job_name(self, user):
        return user.employee_id.job_id.sudo().name if user and user.employee_id and user.employee_id.job_id else ''

    def _format_approval_title(self, level):
        suffix = 'th'
        if level % 100 not in (11, 12, 13):
            suffix = {1: 'st', 2: 'nd', 3: 'rd'}.get(level % 10, 'th')
        return '%s%s Approver By' % (level, suffix)

    def _get_purchase_approval_footer_data(self, doc, prepared_by_name, prepared_by_user_id):
        footer_cols = [{
            'title': 'Purchased By',
            'name': prepared_by_name,
            'position': self._get_user_job_name(doc.create_uid),
            'date': self.get_create_date(doc),
            'user_id': prepared_by_user_id,
        }]
        if not doc:
            return footer_cols

        approval_lines = self.env['dam.step']._get_dam_steps(doc, domain=None)
        if approval_lines:
            for line in approval_lines:
                approval = line
                footer_cols.append({
                    'title': self._format_approval_title(line.level),
                    'name': approval.create_uid.name if approval and approval.create_uid else '',
                    'position': self._get_user_job_name(approval.create_uid) if approval else '',
                    'date': approval.create_date.strftime('%d/%m/%Y') if approval and approval.create_date else '',
                    'approval_id': approval.id if approval else False,
                })
            return footer_cols
        return {}

        # approval_lines = getattr(doc, 'show_approval_line', False)
        # if approval_lines:
        #     approval_lines = approval_lines.sorted(key=lambda line: line.level)
        #     for line in approval_lines:
        #         approval = line.done_approval_id
        #         footer_cols.append({
        #             'title': self._format_approval_title(line.level),
        #             'name': approval.create_uid.name if approval and approval.create_uid else '',
        #             'position': self._get_user_job_name(approval.create_uid) if approval else '',
        #             'date': approval.create_date.strftime('%d/%m/%Y') if approval and approval.create_date else '',
        #             'approval_id': approval.id if approval else False,
        #         })
        #     return footer_cols

        # approvals = self.env['payment.approval'].sudo().search([
        #     ('model', '=', doc._name),
        #     ('res_id', '=', doc.id),
        # ], order='level asc, id asc')
        # for approval in approvals:
        #     prepared_by_user = doc.create_uid if doc and doc.create_uid else False
        #     footer_cols.append({
        #         'title': self._format_approval_title(approval.level),
        #         'name': approval.create_uid.name if approval.create_uid else '',
        #         'position': self._get_user_job_name(prepared_by_user),
        #         'date': approval.create_date.strftime('%d/%m/%Y') if approval.create_date else '',
        #         'approval_id': approval.id,
        #     })
        # return footer_cols

    def _footer_line(
            self, title, name='', date='', user_id=False, position='',
            show_line=True, show_details=True, show_signature=True):
        return {
            'title': title,
            'name': name,
            'date': date,
            'user_id': user_id,
            'position': position,
            'show_line': show_line,
            'show_details': show_details,
            'show_signature': show_signature,
        }

    def _prepared_by(self, doc):
        return {
            'name': self.get_create_user(doc),
            'user_id': doc.create_uid.id if doc and doc.create_uid else False,
            'date': doc.create_date.strftime('%d/%m/%Y') if doc and doc.create_date else '',
        }

    def _get_hod_approval_footer_values(self, doc):
        if not doc:
            return {}

        hod = doc.get_action_user('Reviewed', 'HOD Approved')

        user = hod.get('user')

        if not user:
            return {}

        return {
            'name': user.name,
            'date': hod.get('date') and hod.get('date').strftime('%d/%m/%Y') or '',
            'user_id': user.id,
        }

    def _get_level1_approval_footer_values(self, doc):
        if not doc:
            return {}

        # approval = self.env['payment.approval'].sudo().search([
        #     ('model', '=', doc._name),
        #     ('res_id', '=', doc.id),
        #     ('level', '=', 1),
        # ], order='id asc', limit=1)
        approval = self.env['dam.step']._get_dam_steps(doc, domain=[('level', '=', 1)], order='id asc', limit=1)
        if not approval:
            return {}

        user = approval.create_uid

        return {
            'name': user.name if user else '',
            'date': doc.create_date.strftime('%d/%m/%Y') if doc and doc.create_date else '',
            'user_id': user.id if user else False,
        }

    def _get_final_approval(self, doc):
        if not doc:
            return False

        return self.env['dam.step']._get_dam_steps(doc, domain=None, order='level desc, id desc', limit=1)

        # lines = getattr(doc, 'show_approval_line', False)
        # if lines:
        #     done = lines.filtered(lambda l: l.done_approval_id)
        #     if done:
        #         return done.sorted(key=lambda l: (l.level, l.id))[-1].done_approval_id
        #
        # return self.env['payment.approval'].sudo().search([
        #     ('model', '=', doc._name),
        #     ('res_id', '=', doc.id),
        # ], order='level desc, id desc', limit=1)

    def _get_final_approval_footer_values(self, doc):
        approval = self._get_final_approval(doc)

        if not approval or approval.state != 'approved':
            return {}

        user = approval.approved_by

        return {
            'name': user.name if user else '',
            'date': (
                approval.approved_at.strftime('%d/%m/%Y')
                if approval.approved_at else ''
            ),
            'user_id': user.id if user else False,
            'position': self._get_user_job_name(user),
        }

    def _apply_final_approval_to_approved_by(self, footer_cols, doc):
        final = self._get_final_approval_footer_values(doc)
        if not final:
            return footer_cols

        for col in footer_cols:
            if (col.get('title') or '').strip().lower() == 'approved by':
                # Some reports intentionally show the approval label without
                # exposing the approver's signature, name, or date.
                if col.get('show_details', True):
                    col.update(final)

        return footer_cols
    #for excel report
    def _get_created_approved_by_values(self, doc):
        if not doc:
            return {
                'created_by': '',
                'approved_1_by': '',
                'approved_2_by': '',
            }

        # Created By
        prepared_values = self._prepared_by(doc)

        # Approved 1 By
        level1_values = self._get_level1_approval_footer_values(doc)

        # Approved 2 By
        final_values = self._get_final_approval_footer_values(doc)

        return {
            'created_by': prepared_values.get('name', ''),
            'approved_1_by': level1_values.get('name', ''),
            'approved_2_by': final_values.get('name', ''),
        }

    def get_footer_data(self, doc, report_name):

        prepared = self._prepared_by(doc)
        level1 = self._get_level1_approval_footer_values(doc)
        hod = self._get_hod_approval_footer_values(doc)

        footer_map = {

            # ================= PURCHASE =================
            'custom_report_qweb.report_purchase_report_template': [
                self._footer_line('Requested By', **prepared),

                self._footer_line(
                    'Reviewed By',
                    level1.get('name', ''),
                    level1.get('date', ''),
                    level1.get('user_id', False),
                ),

                self._footer_line('Approved By'),
            ],

            # ================= PURCHASE REQUISITION =================
            'custom_report_qweb.report_purchase_requisition_report_details': [
                self._footer_line('', show_line=False),
                self._footer_line('', show_line=False),
                self._footer_line('Data Key By', **prepared),
            ],

            # ================= PURCHASE ORDER =================
            'custom_report_qweb.report_purchase_order_document': self._get_purchase_approval_footer_data(
                doc, prepared['name'], prepared['user_id']
            ),

            # ================= PURCHASE QUOTATION =================
            'custom_report_qweb.report_purchase_quotation_document': self._get_purchase_approval_footer_data(
                doc, prepared['name'], prepared['user_id']
            ),

            # ================= GOODS RECEIPT =================
            'custom_report_qweb.report_good_receipt_report_details': [
                self._footer_line('Data Key By', **prepared),
                self._footer_line('Checked By'),
                self._footer_line('Approved By'),
            ],
            # ================= Delivery type A =================
            'custom_report_qweb.report_delivery_order_report_details': [
                self._footer_line('Customer Signature'),
                self._footer_line('Approved By'),
                self._footer_line('Checked By'),
                self._footer_line('Proposed By', level1.get('name', ''),
                                  level1.get('date', ''),
                                  level1.get('user_id', False), ),

            ],
            # ================= Delivery type B =================
            'custom_report_qweb.report_delivery_order_non_tax_report_details': [
                self._footer_line('Customer Signature'),
                self._footer_line('Approved By'),
                self._footer_line('Checked By'),
                self._footer_line('Proposed By', level1.get('name', ''),
                                  level1.get('date', ''),
                                  level1.get('user_id', False), ),
            ],

            # ================= MATERIAL REQUISITION =================
            'custom_report_qweb.report_material_requisition_template': [
                self._footer_line('Requested By', **prepared),

                self._footer_line(
                    'HOD Approved By',
                    hod.get('name', ''),
                    hod.get('date', ''),
                    hod.get('user_id', False),
                ),

                self._footer_line('Checked By'),
                self._footer_line('Approved By'),
            ],

            # ================= Purchase RETURN VOUCHER =================
            'custom_report_qweb.report_purchase_return_voucher_details': [
                self._footer_line(
                    'Data Key By',
                    level1.get('name', ''),
                    level1.get('date', ''),
                    level1.get('user_id', False),
                ),
                self._footer_line('Checked By'),
                self._footer_line('Approved By'),
                self._footer_line('Received By'),
            ],
            # ================= RETURN VOUCHER =================
            'custom_report_qweb.report_delivery_order_return_details': [
                self._footer_line(
                    'Data Key By',
                    level1.get('name', ''),
                    level1.get('date', ''),
                    level1.get('user_id', False),
                ),
                self._footer_line('Checked By'),
                self._footer_line('Approved By'),
            ],

            # ================= INTERNAL TRANSFER =================
            'custom_report_qweb.report_internal_transfer_report': [
                self._footer_line('Data Key By', **prepared),
                self._footer_line('Checked By'),
                self._footer_line('Approved By'),
            ],

            # ================= MATERIAL USAGE =================
            'custom_report_qweb.report_material_usage': [
                self._footer_line('Data Key By', **prepared),
                self._footer_line('Checked By'),
                self._footer_line('Approved By'),
            ],
            'custom_report_qweb.report_debit_note_with_tax': [
                self._footer_line('Customer Signature'),
                self._footer_line('Approved By'),
                self._footer_line('Data Key By', **prepared),
            ],

            'custom_report_qweb.report_debit_note_without_tax': [
                self._footer_line('Customer Signature'),
                self._footer_line('Approved By'),
                self._footer_line('Data Key By', **prepared),
            ],
            'custom_report_qweb.report_sale_quotation_report_details': [
                self._footer_line('Customer Signature'),
                self._footer_line('Approved By'),
                self._footer_line('Prepared By', **prepared),
            ],

            'custom_report_qweb.report_t_sale_quotation_report_details': [
                self._footer_line('Customer Signature'),
                self._footer_line('Approved By'),
                self._footer_line('Prepared By', **prepared),
            ],
            'custom_report_qweb.report_sale_confirmation_report_details': [
                self._footer_line('Approved By'),
                self._footer_line('Verified By'),
                self._footer_line('Prepared By', **prepared),
            ],

            'custom_report_qweb.report_sale_confirmation_without_tax_report_details': [
                self._footer_line('Approved By'),
                self._footer_line('Verified By'),
                self._footer_line('Prepared By', **prepared),
            ],
            'custom_report_qweb.report_sale_invoice_with_tax': [
                self._footer_line('Approved By', show_details=False),
                self._footer_line('Verified By', show_details=False),
                self._footer_line('Prepared By', show_signature=False, **prepared),
            ],

            'custom_report_qweb.report_sale_invoice_without_tax': [
                self._footer_line('Approved By', show_details=False),
                self._footer_line('Verified By', show_details=False),
                self._footer_line('Prepared By', show_signature=False, **prepared),
            ],
            'custom_report_qweb.report_vendor_bill': [
                self._footer_line('Prepared By', **prepared),
                self._footer_line('Reviewed By'),
                self._footer_line('Approved By'),
            ],
            'custom_report_qweb.report_credit_note_with_tax': [
                self._footer_line('Approved By',show_details=False),
                self._footer_line('Verified By',show_details=False),
                self._footer_line('Prepared By',show_signature=False, **prepared),
            ],

            'custom_report_qweb.report_credit_note_without_tax': [
                self._footer_line('Approved By', show_details=False),
                self._footer_line('Verified By', show_details=False),
                self._footer_line('Prepared By', show_signature=False, **prepared),
            ],
            'custom_report_qweb.shipping_tax_template_static': [
                self._footer_line('Approved By'),
                self._footer_line('Data Key By', **prepared),
            ],

            'custom_report_qweb.shipping_notax_template_static': [
                self._footer_line('Approved By'),
                self._footer_line('Data Key By', **prepared),
            ],

            'custom_report_qweb.report_shipping_order_without_tax': [
                self._footer_line('Approved By'),
                self._footer_line('Data Key By', **prepared),
            ],
        }

        footer_cols = footer_map.get(report_name, [])
        return self._apply_final_approval_to_approved_by(footer_cols, doc)
