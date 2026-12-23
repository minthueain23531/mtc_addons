# -*- coding: utf-8 -*-

from odoo import Command
from odoo.tests import tagged
from odoo.exceptions import UserError
from odoo.addons.mrp_subcontracting.tests.common import (
    TestMrpSubcontractingCommon,
)


@tagged('post_install', '-at_install')
class TestSubcontractResupplyPickingGroup(TestMrpSubcontractingCommon):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.finished_2 = cls.env['product.product'].create({
            'name': 'Finished 2',
            'is_storable': True,
            'categ_id': cls.env.ref('product.product_category_all').id,
        })
        cls.component_3 = cls.env['product.product'].create({
            'name': 'Component 3',
            'is_storable': True,
            'categ_id': cls.env.ref('product.product_category_all').id,
        })
        cls.env['mrp.bom'].create({
            'product_tmpl_id': cls.finished_2.product_tmpl_id.id,
            'type': 'subcontract',
            'subcontractor_ids': [Command.set(cls.subcontractor_partner1.ids)],
            'bom_line_ids': [
                Command.create({
                    'product_id': cls.comp1.id,
                    'product_qty': 3.0,
                }),
                Command.create({
                    'product_id': cls.component_3.id,
                    'product_qty': 2.0,
                }),
            ],
        })
        route = cls.env.ref(
            'mrp_subcontracting.route_resupply_subcontractor_mto'
        )
        (cls.comp1 | cls.comp2 | cls.component_3).route_ids = [
            Command.link(route.id)
        ]
        products = (
                cls.finished | cls.finished_2 | cls.comp1 | cls.comp2 |
                cls.component_3
        )
        if 'inventory_uom_id' in products._fields:
            for product in products:
                product.inventory_uom_id = product.uom_id

    def test_two_finished_products_share_one_resupply_picking(self):
        purchase = self.env['purchase.order'].create({
            'partner_id': self.subcontractor_partner1.id,
            'order_line': [
                Command.create({
                    'name': self.finished.name,
                    'product_id': self.finished.id,
                    'product_qty': 1.0,
                    'product_uom': self.finished.uom_id.id,
                    'price_unit': 10.0,
                }),
                Command.create({
                    'name': self.finished_2.name,
                    'product_id': self.finished_2.id,
                    'product_qty': 1.0,
                    'product_uom': self.finished_2.uom_id.id,
                    'price_unit': 20.0,
                }),
            ],
        })

        purchase.with_context(rollback=True).button_confirm()

        resupplies = purchase._get_subcontracting_resupplies()
        self.assertEqual(len(purchase.picking_ids), 1)
        self.assertEqual(len(resupplies), 1)
        self.assertTrue(resupplies.subcontract_resupply_receipt_id)
        self.assertEqual(
            resupplies.move_ids.product_id,
            self.comp1 | self.comp2 | self.component_3,
        )
        self.assertEqual(len(resupplies.move_ids.mapped('group_id')), 2)
        common_component_moves = resupplies.move_ids.filtered(
            lambda move: move.product_id == self.comp1
        )
        self.assertEqual(
            len(common_component_moves),
            2,
            'A common component must stay split by finished product.',
        )
        self.assertEqual(
            set(common_component_moves.mapped('group_id')),
            set(resupplies.move_ids.mapped('group_id')),
        )

        productions = purchase.picking_ids._get_subcontract_production()
        cancelled_production = productions.filtered(
            lambda production: production.product_id == self.finished
        )
        cancelled_production.action_cancel()

        self.assertNotEqual(resupplies.state, 'cancel')
        remaining_moves = resupplies.move_ids.filtered(
            lambda move: move.state != 'cancel'
        )
        self.assertIn(self.component_3, remaining_moves.product_id)

    def test_finished_goods_receipt_requires_done_resupply(self):
        purchase = self.env['purchase.order'].create({
            'partner_id': self.subcontractor_partner1.id,
            'order_line': [Command.create({
                'name': self.finished.name,
                'product_id': self.finished.id,
                'product_qty': 1.0,
                'product_uom': self.finished.uom_id.id,
                'price_unit': 10.0,
            })],
        })
        purchase.button_confirm()

        receipt = purchase.picking_ids
        resupply = purchase._get_subcontracting_resupplies()
        self.assertEqual(len(receipt), 1)
        self.assertEqual(len(resupply), 1)

        receipt.move_ids.quantity = 1.0
        receipt.move_ids.picked = True

        with self.assertRaisesRegex(UserError, "raw material resupply"):
            receipt.button_validate()

        resupply.move_ids.quantity = 1.0
        resupply.move_ids.picked = True
        resupply.button_validate()

        receipt.button_validate()
        self.assertEqual(receipt.state, 'done')
