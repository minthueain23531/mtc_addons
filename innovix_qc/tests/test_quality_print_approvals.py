import base64

from odoo.tests import TransactionCase, tagged


@tagged('post_install', '-at_install')
class TestQualityPrintApprovals(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        picking_type = cls.env.ref('stock.picking_type_in')
        cls.picking = cls.env['stock.picking'].create({
            'picking_type_id': picking_type.id,
            'location_id': picking_type.default_location_src_id.id,
            'location_dest_id': picking_type.default_location_dest_id.id,
            'company_id': cls.env.company.id,
        })
        cls.product = cls.env['product.product'].create({'name': 'QC Approval Print Product'})
        cls.signature = base64.b64encode(b'approval-signature-test')

    def _create_request(self, method_name, state='done', step_state='approved', document_stamp=None,
                        approved_levels=None, signature=None):
        request = self.env['dam.request'].sudo().create({
            'name': 'QC approval test',
            'model_name': 'stock.picking',
            'res_id': self.picking.id,
            'document_name': self.picking.display_name,
            'method_name': method_name,
            'button_label': method_name,
            'company_id': self.picking.company_id.id,
            'requested_by': self.env.user.id,
            'document_stamp': document_stamp or self.picking.write_date.isoformat(),
            'state': state,
            'approval_basis': {
                'company_id': self.picking.company_id.id,
                'domain': [],
                'type': 'none',
            },
        })
        for level in (1, 2, 3):
            is_approved = level in approved_levels if approved_levels is not None else step_state == 'approved'
            self.env['dam.step'].sudo().create({
                'request_id': request.id,
                'level': level,
                'state': 'approved' if is_approved else 'pending',
                'approved_by': self.env.user.id if is_approved else False,
                'signature': (signature or self.signature) if is_approved else False,
            })
        return request

    def _print_wizard(self, inspection_type):
        return self.env['quality.print.control'].with_context(
            active_model='stock.picking',
            active_ids=self.picking.ids,
        ).new({
            'product_id': self.product.id,
            'res_id': self.picking.id,
            'res_model': 'stock.picking',
            'inspection_type': inspection_type,
        })

    def test_approval_signatures_map_by_inspection_and_level(self):
        cases = (
            ('mill_test', 'action_mill_test_qc_approve'),
            ('visual', 'action_visual_qc_approve'),
            ('detailed', 'action_detail_qc_approve'),
        )
        for inspection_type, method_name in cases:
            with self.subTest(inspection_type=inspection_type):
                self._create_request(method_name)
                values = self._print_wizard(inspection_type).get_approval_signatures()
                for slot in ('prepared_by', 'checked_by', 'approved_by'):
                    self.assertEqual(values[slot]['name'], self.env.user.name)
                    self.assertEqual(values[slot]['signature'], self.signature.decode())

    def test_each_print_uses_its_own_changed_approval_and_only_approved_levels(self):
        cases = (
            ('mill_test', 'action_mill_test_qc_approve', base64.b64encode(b'mill-test-signature')),
            ('visual', 'action_visual_qc_approve', base64.b64encode(b'visual-signature')),
            ('detailed', 'action_detail_qc_approve', base64.b64encode(b'detailed-signature')),
        )
        expected_signatures = {}
        for inspection_type, method_name, signature in cases:
            expected_signatures[inspection_type] = signature.decode()
            self._create_request(
                method_name,
                document_stamp='older-document-version',
                approved_levels=(1,),
                signature=signature,
            )

        for inspection_type, _method_name, _signature in cases:
            with self.subTest(inspection_type=inspection_type):
                values = self._print_wizard(inspection_type).get_approval_signatures()
                self.assertEqual(values['prepared_by']['name'], self.env.user.name)
                self.assertEqual(values['prepared_by']['signature'], expected_signatures[inspection_type])
                for slot in ('checked_by', 'approved_by'):
                    self.assertEqual(values[slot], {'name': '', 'signature': ''})

    def test_unapproved_levels_do_not_show_name_or_signature(self):
        self._create_request(
            'action_mill_test_qc_approve',
            state='pending',
            step_state='pending',
        )
        values = self._print_wizard('mill_test').get_approval_signatures()
        self.assertEqual(values, {
            'prepared_by': {'name': '', 'signature': ''},
            'checked_by': {'name': '', 'signature': ''},
            'approved_by': {'name': '', 'signature': ''},
        })

    def test_reset_request_does_not_show_old_signatures(self):
        self._create_request(
            'action_mill_test_qc_approve',
            state='reset',
        )
        values = self._print_wizard('mill_test').get_approval_signatures()
        self.assertFalse(any(value['signature'] for value in values.values()))
