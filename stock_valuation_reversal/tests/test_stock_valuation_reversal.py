from odoo.addons.stock_account.tests.test_stockvaluationlayer import (
    TestStockValuationCommon,
)
from odoo.addons.stock_account.tests.test_stockvaluation import _create_accounting_data


class TestStockValuationReversal(TestStockValuationCommon):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        stock_input, stock_output, stock_valuation, expense, journal = (
            _create_accounting_data(cls.env)
        )
        cls.product1.categ_id = cls.env["product.category"].create({
            "name": "Exact Reversal Test Category",
            "property_valuation": "real_time",
            "property_stock_account_input_categ_id": stock_input.id,
            "property_stock_account_output_categ_id": stock_output.id,
            "property_stock_valuation_account_id": stock_valuation.id,
            "property_stock_journal": journal.id,
        })
        cls.product1.property_account_expense_id = expense

    def _create_reversal(self, source_move, quantity):
        wizard = self.env["stock.return.picking"].with_context(
            active_model="stock.picking",
            active_id=source_move.picking_id.id,
            active_ids=source_move.picking_id.ids,
            valuation_reversal_mode=True,
        ).create({"picking_id": source_move.picking_id.id})
        wizard.product_return_moves.filtered(
            lambda line: line.move_id == source_move
        ).quantity = quantity
        action = wizard.action_create_valuation_reversal()
        reversal = self.env["stock.picking"].browse(action["res_id"])
        reversal.move_ids.quantity = quantity
        reversal.move_ids.picked = True
        reversal.action_validate_valuation_reversal()
        self.assertEqual(reversal.state, "done")
        self.assertTrue(reversal.valuation_reversal_applied)
        return reversal

    def test_effective_layers_include_nested_children(self):
        self.product1.standard_price = 10
        move = self._make_in_move(self.product1, 1, unit_cost=10, create_picking=True)
        root = move.stock_valuation_layer_ids
        child = self.env["stock.valuation.layer"].create({
            "company_id": self.env.company.id,
            "product_id": self.product1.id,
            "stock_valuation_layer_id": root.id,
            "quantity": 0,
            "value": 2,
        })
        grandchild = self.env["stock.valuation.layer"].create({
            "company_id": self.env.company.id,
            "product_id": self.product1.id,
            "stock_valuation_layer_id": child.id,
            "quantity": 0,
            "value": 3,
        })
        layers = self.env["stock.picking"]._get_effective_layers_by_move(move)[move.id]
        self.assertEqual(layers, root | child | grandchild)
        self.assertEqual(sum(layers.mapped("value")), 15)

    def test_standard_return_workflow_is_not_marked_as_reversal(self):
        self.product1.standard_price = 10
        source = self._make_in_move(self.product1, 1, unit_cost=10, create_picking=True)
        wizard = self.env["stock.return.picking"].with_context(
            active_model="stock.picking",
            active_id=source.picking_id.id,
            active_ids=source.picking_id.ids,
        ).create({"picking_id": source.picking_id.id})
        wizard.product_return_moves.quantity = 1
        action = wizard.action_create_returns()
        standard_return = self.env["stock.picking"].browse(action["res_id"])
        self.assertFalse(standard_return.is_valuation_reversal)
        self.assertFalse(standard_return.move_ids.valuation_reversal_source_move_id)

    def test_payment_approval_resumes_exact_reversal_action(self):
        picking = self.env["stock.picking"].create({
            "picking_type_id": self.picking_type_in.id,
            "location_id": self.stock_location.id,
            "location_dest_id": self.supplier_location.id,
            "is_valuation_reversal": True,
        })
        approval_action = {
            "type": "ir.actions.act_window",
            "res_model": "payment.approval",
            "context": {"default_model": "stock.picking", "keep_me": True},
        }

        result = picking._prepare_valuation_reversal_resume_action(approval_action)

        self.assertTrue(result["context"]["keep_me"])
        self.assertEqual(
            result["context"]["default_action"],
            'self.env["stock.picking"].browse(%d)'
            '.with_context(rollback=True)'
            '.action_validate_valuation_reversal()' % picking.id,
        )

    def test_non_approval_action_is_unchanged(self):
        picking = self.env["stock.picking"].create({
            "picking_type_id": self.picking_type_in.id,
            "location_id": self.stock_location.id,
            "location_dest_id": self.supplier_location.id,
            "is_valuation_reversal": True,
        })
        action = {"type": "ir.actions.act_window", "res_model": "stock.backorder.confirmation"}
        self.assertIs(picking._prepare_valuation_reversal_resume_action(action), action)

    def test_avco_reversal_and_reversal_of_reversal(self):
        self.product1.categ_id.property_cost_method = "average"
        self._make_in_move(self.product1, 10, unit_cost=100, create_picking=True)
        source = self._make_in_move(self.product1, 20, unit_cost=200, create_picking=True)
        self.assertAlmostEqual(self.product1.standard_price, 166.67, places=2)

        reversal = self._create_reversal(source, 20)
        self.assertEqual(len(reversal.move_ids.stock_valuation_layer_ids), 1)
        self.assertFalse(reversal.move_ids.stock_valuation_layer_ids.is_valuation_reversal_adjustment)
        self.assertEqual(reversal.move_ids.stock_valuation_layer_ids.unit_cost, 200)
        self.assertEqual(len(reversal.move_ids.stock_valuation_layer_ids.account_move_id), 1)
        self.assertEqual(
            sum(reversal.move_ids.stock_valuation_layer_ids.account_move_id.line_ids.mapped("debit")),
            4000,
        )
        self.assertEqual(sum(reversal.move_ids.stock_valuation_layer_ids.mapped("value")), -4000)
        self.assertEqual(self.product1.quantity_svl, 10)
        self.assertEqual(self.product1.value_svl, 1000)
        self.assertEqual(self.product1.standard_price, 100)

        restored = self._create_reversal(reversal.move_ids, 20)
        self.assertEqual(sum(restored.move_ids.stock_valuation_layer_ids.mapped("value")), 4000)
        self.assertEqual(self.product1.quantity_svl, 30)
        self.assertEqual(self.product1.value_svl, 5000)
        self.assertAlmostEqual(self.product1.standard_price, 166.67, places=2)

    def test_avco_reversal_with_account_audit_trail(self):
        self.env.company.check_account_audit_trail = True
        self.product1.categ_id.property_cost_method = "average"
        self._make_in_move(self.product1, 10, unit_cost=100, create_picking=True)
        source = self._make_in_move(self.product1, 20, unit_cost=200, create_picking=True)

        reversal = self._create_reversal(source, 1)
        layer = reversal.move_ids.stock_valuation_layer_ids

        self.assertEqual(layer.unit_cost, 200)
        self.assertEqual(layer.value, -200)
        self.assertEqual(len(layer.account_move_id), 1)
        self.assertEqual(layer.account_move_id.state, "posted")
        self.assertEqual(sum(layer.account_move_id.line_ids.mapped("debit")), 200)

    def test_fifo_reversal_uses_default_fifo(self):
        self.product1.categ_id.property_cost_method = "fifo"
        self._make_in_move(self.product1, 10, unit_cost=100, create_picking=True)
        source = self._make_in_move(self.product1, 20, unit_cost=200, create_picking=True)

        reversal = self._create_reversal(source, 20)
        self.assertEqual(len(reversal.move_ids.stock_valuation_layer_ids), 1)
        self.assertFalse(reversal.move_ids.stock_valuation_layer_ids.is_valuation_reversal_adjustment)
        self.assertEqual(reversal.move_ids.stock_valuation_layer_ids.unit_cost, 150)
        self.assertEqual(sum(reversal.move_ids.stock_valuation_layer_ids.mapped("value")), -3000)
        self.assertEqual(self.product1.quantity_svl, 10)
        self.assertEqual(self.product1.value_svl, 2000)
        self.assertEqual(self.product1.standard_price, 200)

    def test_standard_reversal_does_not_change_standard_price(self):
        self.product1.categ_id.property_cost_method = "standard"
        self.product1.standard_price = 100
        source = self._make_in_move(self.product1, 10, unit_cost=100, create_picking=True)
        self.product1.standard_price = 200

        reversal = self._create_reversal(source, 10)
        self.assertEqual(len(reversal.move_ids.stock_valuation_layer_ids), 1)
        self.assertFalse(reversal.move_ids.stock_valuation_layer_ids.is_valuation_reversal_adjustment)
        self.assertEqual(reversal.move_ids.stock_valuation_layer_ids.unit_cost, 200)
        self.assertEqual(sum(reversal.move_ids.stock_valuation_layer_ids.mapped("value")), -2000)
        self.assertEqual(self.product1.standard_price, 200)

    def test_avco_customer_return_uses_current_average(self):
        self.product1.categ_id.property_cost_method = "average"
        self._make_in_move(self.product1, 10, unit_cost=10, create_picking=True)
        delivery = self._make_out_move(self.product1, 2, create_picking=True)
        self._make_in_move(self.product1, 8, unit_cost=20, create_picking=True)
        self.assertEqual(self.product1.standard_price, 15)
        wizard = self.env["stock.return.picking"].with_context(
            active_model="stock.picking", active_id=delivery.picking_id.id,
        ).create({"picking_id": delivery.picking_id.id})
        wizard.product_return_moves.quantity = 1
        action = wizard.action_create_returns()
        picking = self.env["stock.picking"].browse(action["res_id"])
        picking.move_ids.quantity = 1
        picking.move_ids.picked = True
        picking.with_context(skip_backorder=True).button_validate()
        self.assertEqual(picking.state, "done")
        self.assertEqual(sum(picking.move_ids.stock_valuation_layer_ids.mapped("value")), 15)
        self.assertEqual(self.product1.standard_price, 15)
        self.assertEqual(sum(picking.move_ids.stock_valuation_layer_ids.account_move_id.line_ids.mapped("debit")), 15)

    def test_avco_delivery_reversal_retains_source_cost(self):
        self.product1.categ_id.property_cost_method = "average"
        self._make_in_move(self.product1, 10, unit_cost=10, create_picking=True)
        delivery = self._make_out_move(self.product1, 2, create_picking=True)
        self._make_in_move(self.product1, 8, unit_cost=20, create_picking=True)
        reversal = self._create_reversal(delivery, 1)
        self.assertEqual(sum(reversal.move_ids.stock_valuation_layer_ids.mapped("value")), 10)
        restored = self._create_reversal(reversal.move_ids, 1)
        self.assertEqual(sum(restored.move_ids.stock_valuation_layer_ids.mapped("value")), -10)
