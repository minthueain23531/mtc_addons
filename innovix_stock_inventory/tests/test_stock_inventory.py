from odoo.exceptions import ValidationError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase


@tagged('post_install', '-at_install')
class TestStockInventory(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.location = cls.env['stock.warehouse'].search([
            ('company_id', '=', cls.env.company.id),
        ], limit=1).lot_stock_id
        cls.uom = cls.env.ref('uom.product_uom_unit')
        cls.product = cls.env['product.product'].create({
            'name': 'Inventory Adjustment Test Product',
            'type': 'consu',
            'is_storable': True,
            'uom_id': cls.uom.id,
            'uom_po_id': cls.uom.id,
        })

    def _create_line(self, **line_values):
        inventory = self.env['stock.inventory'].create({
            'name': 'Test Inventory',
            'adjust_type': line_values.pop('adjust_type', 'type_2'),
            'type': 'product',
            'location_id': self.location.id,
            'product_ids': [(6, 0, self.product.ids)],
        })
        values = {
            'inventory_id': inventory.id,
            'product_id': self.product.id,
            'product_uom_id': self.uom.id,
            'location_id': self.location.id,
            'theoretical_qty': 10.0,
        }
        values.update(line_values)
        return self.env['stock.inventory.line'].create(values)

    def test_physical_full_deficit_is_negative_difference(self):
        line = self._create_line(deficit=10.0)
        self.assertEqual(line.difference_qty, -10.0)

    def test_physical_surplus_is_positive_difference(self):
        line = self._create_line(surplus=2.0)
        self.assertEqual(line.difference_qty, 2.0)

    def test_surplus_and_deficit_are_mutually_exclusive(self):
        with self.assertRaises(ValidationError):
            self._create_line(surplus=1.0, deficit=1.0)

    def test_move_values_use_odoo_18_move_line_fields(self):
        line = self._create_line(product_qty=8.0, adjust_type='type_1')
        values = line._get_move_values(
            2.0, self.location.id, line._get_virtual_location().id, True
        )
        move_line_values = values['move_line_ids'][0][2]
        self.assertEqual(values['date'], line.inventory_date)
        self.assertEqual(values['back_date'], line.inventory_date)
        self.assertEqual(values['custom_unit_cost'], line.approve_cost)
        self.assertEqual(move_line_values['quantity'], 2.0)
        self.assertNotIn('qty_done', move_line_values)
        self.assertNotIn('quantity_product_uom', move_line_values)
