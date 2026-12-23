from odoo import fields
from odoo.addons.stock_account.tests.test_stockvaluation import _create_accounting_data
from odoo.addons.stock_account.tests.test_stockvaluationlayer import TestStockValuationCommon


class TestPurchaseStockPriceRevaluation(TestStockValuationCommon):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        stock_input, stock_output, stock_valuation, expense, journal = (
            _create_accounting_data(cls.env)
        )
        cls.stock_input = stock_input
        cls.stock_output = stock_output
        cls.stock_valuation = stock_valuation
        cls.cogs_shortage = expense
        cls.stock_journal = journal
        cls.purchase_journal = cls.env["account.journal"].create({
            "name": "Revaluation Purchases",
            "code": "RVPUR",
            "type": "purchase",
            "company_id": cls.env.company.id,
        })
        cls.category = cls.env["product.category"].create({
            "name": "Location Price Revaluation",
            "property_cost_method": "average",
            "property_valuation": "real_time",
            "property_stock_account_input_categ_id": stock_input.id,
            "property_stock_account_output_categ_id": stock_output.id,
            "property_stock_valuation_account_id": stock_valuation.id,
            "property_stock_journal": journal.id,
            "property_cogs_shortage_account_categ_id": expense.id,
        })
        cls.product1.categ_id = cls.category
        cls.product1.property_account_expense_id = expense
        if "inventory_uom_id" in cls.product1._fields:
            cls.product1.inventory_uom_id = cls.product1.uom_id
        cls.vendor = cls.env["res.partner"].create({"name": "Revaluation Vendor"})

    def _receive_purchase(self, product, quantity, price):
        po = self.env["purchase.order"].create({
            "partner_id": self.vendor.id,
            "order_line": [(0, 0, {
                "name": product.name,
                "product_id": product.id,
                "product_qty": quantity,
                "product_uom": product.uom_po_id.id,
                "price_unit": price,
                "taxes_id": [(5, 0, 0)],
            })],
        })
        po.button_confirm()
        receipt = po.picking_ids
        receipt.picking_type_id.use_transportation_charges = False
        receipt.move_ids.quantity = quantity
        receipt.move_ids.picked = True
        receipt.button_validate()
        packing = self.env["packing.lists"].create({
            "type": "receipt",
            "partner_id": self.vendor.id,
            "purchase_order_id": po.id,
            "picking_type_id": receipt.picking_type_id.id,
            "location_dest_id": receipt.location_dest_id.id,
            "state": "done",
        })
        packing_line = self.env["packing.lists.line"].create({
            "packing_lists_id": packing.id,
            "product_id": product.id,
            "uom_id": product.uom_po_id.id,
            "packing_qty": quantity,
            "price_unit": price,
            "purchase_line_id": po.order_line.id,
        })
        receipt.packing_lists_id = packing
        receipt.move_ids.packing_lists_line_id = packing_line
        return po, packing, packing_line

    def _post_bill(
        self, po, packing, packing_line, quantity, price, discount=0.0, taxes=None
    ):
        bill = self.env["account.move"].with_context(default_move_type="in_invoice").create({
            "move_type": "in_invoice",
            "invoice_date": fields.Date.context_today(self.env.user),
            "date": fields.Date.context_today(self.env.user),
            "partner_id": self.vendor.id,
            "packing_lists_id": packing.id,
            "invoice_line_ids": [(0, 0, {
                "name": po.order_line.product_id.name,
                "product_id": po.order_line.product_id.id,
                "product_uom_id": po.order_line.product_uom.id,
                "quantity": quantity,
                "price_unit": price,
                "discount": discount,
                "tax_ids": [(6, 0, taxes.ids)] if taxes else [(5, 0, 0)],
                "purchase_line_id": po.order_line.id,
                "packing_list_line_id": packing_line.id,
                "account_id": self.stock_input.id,
            })],
        })
        # The client database installs payment_approval_matrix.  Its documented
        # rollback context bypasses the interactive approval UI for test data.
        bill.with_context(rollback=True).action_post()
        return bill

    def _validate_revaluation(self, bill):
        revaluation = bill.purchase_stock_revaluation_id
        revaluation.action_submit()
        revaluation.action_validate()
        return revaluation

    def test_bill_post_creates_draft_record_without_entry(self):
        po, packing, packing_line = self._receive_purchase(self.product1, 10, 100)
        bill = self._post_bill(po, packing, packing_line, 10, 300)

        self.assertTrue(bill.purchase_stock_revaluation_id)
        self.assertEqual(bill.purchase_stock_revaluation_id.state, "draft")
        self.assertFalse(bill.purchase_stock_revaluation_id.entry_id)
        self.assertEqual(bill.purchase_stock_revaluation_id.line_ids.closing_qty, 10)

    def test_partial_out_posts_closing_and_cogs_in_one_entry(self):
        po, packing, packing_line = self._receive_purchase(self.product1, 10, 100)
        self._make_out_move(self.product1, 2, create_picking=True)
        bill = self._post_bill(po, packing, packing_line, 10, 300)
        revaluation = self._validate_revaluation(bill)

        self.assertEqual(revaluation.state, "validated")
        self.assertEqual(revaluation.entry_id.state, "posted")
        self.assertEqual(len(revaluation.entry_id.line_ids), 4)
        closing = revaluation.entry_id.line_ids.filtered(
            lambda line: line.purchase_price_revaluation_kind == "closing"
        )
        cogs = revaluation.entry_id.line_ids.filtered(
            lambda line: line.purchase_price_revaluation_kind == "cogs"
        )
        self.assertEqual(sum(closing.mapped("debit")), 1600)
        self.assertEqual(sum(cogs.mapped("debit")), 400)
        self.assertEqual(
            cogs.filtered(lambda line: line.debit).account_id,
            self.stock_output,
        )
        self.assertFalse(cogs.filtered(
            lambda line: line.account_id == self.cogs_shortage
        ))

    def test_internal_transfer_moves_closing_between_locations_not_cogs(self):
        po, packing, packing_line = self._receive_purchase(self.product1, 10, 100)
        selected_location = po.picking_ids.location_dest_id
        destination = self.env["stock.location"].create({
            "name": "Revaluation Internal Destination",
            "location_id": self.stock_location.location_id.id,
            "usage": "internal",
            "company_id": self.env.company.id,
        })
        move = self.env["stock.move"].create({
            "name": "Internal transfer before vendor bill",
            "product_id": self.product1.id,
            "location_id": selected_location.id,
            "location_dest_id": destination.id,
            "product_uom": self.product1.uom_id.id,
            "product_uom_qty": 4,
        })
        move._action_confirm()
        move._action_assign()
        move.picked = True
        move._action_done()
        bill = self._post_bill(po, packing, packing_line, 10, 300)
        lines = bill.purchase_stock_revaluation_id.line_ids

        self.assertEqual(len(lines), 1)
        self.assertEqual(sum(lines.mapped("closing_qty")), 6)
        self.assertEqual(sum(lines.mapped("system_cogs_qty")), 0)
        self.assertEqual(
            {line.location_id: line.closing_qty for line in lines},
            {selected_location: 6},
        )

    def test_unrelated_grn_location_does_not_create_revaluation_line(self):
        po, packing, packing_line = self._receive_purchase(self.product1, 10, 100)
        selected_location = po.picking_ids.location_dest_id
        other_location = self.env["stock.location"].create({
            "name": "Unrelated GRN Location",
            "location_id": selected_location.location_id.id,
            "usage": "internal",
            "company_id": self.env.company.id,
        })
        unrelated_move = self.env["stock.move"].create({
            "name": "Unrelated receipt for the same product",
            "product_id": self.product1.id,
            "location_id": self.env.ref("stock.stock_location_suppliers").id,
            "location_dest_id": other_location.id,
            "product_uom": self.product1.uom_id.id,
            "product_uom_qty": 7,
        })
        unrelated_move._action_confirm()
        unrelated_move.quantity = 7
        unrelated_move.picked = True
        unrelated_move._action_done()

        bill = self._post_bill(po, packing, packing_line, 10, 300)
        lines = bill.purchase_stock_revaluation_id.line_ids

        self.assertEqual(len(lines), 1)
        self.assertEqual(lines.location_id, selected_location)
        self.assertEqual(lines.closing_qty, 10)

    def test_difference_uses_full_bill_and_full_grn_totals(self):
        po, packing, packing_line = self._receive_purchase(self.product1, 10, 100)
        bill = self._post_bill(po, packing, packing_line, 6, 300)
        line = bill.purchase_stock_revaluation_id.line_ids

        self.assertEqual(line.bill_total_amount, 1800)
        self.assertEqual(line.grn_total_cost, 1000)
        self.assertEqual(line.difference, 800)

    def test_bill_total_uses_discounted_price_subtotal(self):
        po, packing, packing_line = self._receive_purchase(self.product1, 10, 100)
        bill = self._post_bill(
            po, packing, packing_line, 10, 300, discount=10
        )
        line = bill.purchase_stock_revaluation_id.line_ids

        self.assertEqual(bill.invoice_line_ids.price_subtotal, 2700)
        self.assertEqual(line.bill_total_amount, 2700)
        self.assertEqual(line.bill_price, 270)
        self.assertEqual(line.difference, 1700)

    def test_bill_total_uses_untaxed_subtotal_for_price_included_tax(self):
        tax = self.env["account.tax"].create({
            "name": "Revaluation price-included purchase tax",
            "amount": 10,
            "amount_type": "percent",
            "type_tax_use": "purchase",
            "price_include": True,
        })
        po, packing, packing_line = self._receive_purchase(self.product1, 10, 100)
        bill = self._post_bill(
            po, packing, packing_line, 10, 110, taxes=tax
        )
        invoice_line = bill.invoice_line_ids.filtered(
            lambda candidate: candidate.product_id == self.product1
        )
        line = bill.purchase_stock_revaluation_id.line_ids

        self.assertEqual(invoice_line.price_subtotal, 1000)
        self.assertEqual(line.bill_total_amount, 1000)
        self.assertEqual(line.bill_price, 100)
        self.assertEqual(line.difference, 0)

    def test_cogs_is_suppressed_when_closing_covers_grn_quantity(self):
        po, packing, packing_line = self._receive_purchase(self.product1, 10, 100)
        self._make_out_move(self.product1, 2, create_picking=True)
        self._make_in_move(self.product1, 5, 100, create_picking=True)
        bill = self._post_bill(po, packing, packing_line, 10, 300)
        revaluation = self._validate_revaluation(bill)

        self.assertGreater(sum(revaluation.line_ids.mapped("system_cogs_qty")), 0)
        self.assertGreaterEqual(sum(revaluation.line_ids.mapped("closing_qty")), 10)
        self.assertFalse(revaluation.entry_id.line_ids.filtered(
            lambda line: line.purchase_price_revaluation_kind == "cogs"
        ))
        self.assertEqual(sum(revaluation.entry_id.line_ids.mapped("debit")), 2000)

    def test_manual_mode_posts_full_difference_to_cogs_without_svl(self):
        po, packing, packing_line = self._receive_purchase(self.product1, 10, 100)
        bill = self._post_bill(po, packing, packing_line, 10, 300)
        revaluation = bill.purchase_stock_revaluation_id
        cost_before = self.product1.standard_price

        revaluation.mode = "manual"
        revaluation.action_recompute()

        self.assertEqual(len(revaluation.line_ids), 1)
        self.assertFalse(revaluation.line_ids.location_id)
        self.assertEqual(revaluation.line_ids.difference, 2000)
        self.assertEqual(revaluation.line_ids.closing_amount, 0)
        self.assertEqual(revaluation.line_ids.cogs_amount, 2000)

        revaluation.action_submit()
        revaluation.action_validate()

        entry_lines = revaluation.entry_id.line_ids
        self.assertEqual(len(entry_lines), 2)
        self.assertFalse(entry_lines.filtered(
            lambda line: line.purchase_price_revaluation_kind == "closing"
        ))
        self.assertEqual(sum(entry_lines.mapped("debit")), 2000)
        self.assertEqual(sum(entry_lines.mapped("credit")), 2000)
        self.assertEqual(
            entry_lines.filtered(lambda line: line.debit).account_id,
            self.cogs_shortage,
        )
        self.assertFalse(entry_lines.filtered(
            lambda line: line.account_id == self.stock_output
        ))
        self.assertFalse(self.env["stock.valuation.layer"].search_count([
            ("purchase_stock_revaluation_line_id", "=", revaluation.line_ids.id),
        ]))
        self.assertEqual(self.product1.standard_price, cost_before)

    def test_manual_mode_reverses_accounts_for_negative_difference(self):
        po, packing, packing_line = self._receive_purchase(self.product1, 10, 100)
        bill = self._post_bill(po, packing, packing_line, 10, 50)
        revaluation = bill.purchase_stock_revaluation_id
        revaluation.mode = "manual"
        revaluation.action_recompute()
        revaluation.action_submit()
        revaluation.action_validate()

        cogs_line = revaluation.entry_id.line_ids.filtered(
            lambda line: line.account_id == self.cogs_shortage
        )
        input_line = revaluation.entry_id.line_ids.filtered(
            lambda line: line.account_id == self.stock_input
        )
        self.assertEqual(revaluation.line_ids.difference, -500)
        self.assertEqual(cogs_line.credit, 500)
        self.assertEqual(input_line.debit, 500)

    def test_bill_reset_to_draft_reverses_validated_revaluation(self):
        po, packing, packing_line = self._receive_purchase(self.product1, 10, 100)
        bill = self._post_bill(po, packing, packing_line, 10, 300)
        revaluation = self._validate_revaluation(bill)
        original_entry = revaluation.entry_id
        original_layers = original_entry.stock_valuation_layer_ids

        bill.button_draft()

        self.assertEqual(bill.state, "draft")
        self.assertFalse(bill.purchase_stock_revaluation_id)
        self.assertEqual(revaluation.state, "cancel")
        self.assertEqual(
            revaluation.cancellation_date,
            fields.Date.context_today(self.env.user),
        )
        self.assertEqual(original_entry.state, "posted")
        self.assertEqual(revaluation.reversal_entry_id.state, "posted")
        self.assertEqual(
            sum(original_entry.line_ids.mapped("balance"))
            + sum(revaluation.reversal_entry_id.line_ids.mapped("balance")),
            0,
        )
        reversal_layers = revaluation.reversal_entry_id.stock_valuation_layer_ids
        self.assertEqual(len(reversal_layers), len(original_layers))
        self.assertEqual(
            sum(original_layers.mapped("value")) + sum(reversal_layers.mapped("value")),
            0,
        )

        bill.with_context(rollback=True).action_post()

        self.assertTrue(bill.purchase_stock_revaluation_id)
        self.assertNotEqual(bill.purchase_stock_revaluation_id, revaluation)
        self.assertEqual(bill.purchase_stock_revaluation_id.state, "draft")

    def test_cancelling_revaluation_twice_does_not_duplicate_reversal(self):
        po, packing, packing_line = self._receive_purchase(self.product1, 10, 100)
        bill = self._post_bill(po, packing, packing_line, 10, 300)
        revaluation = self._validate_revaluation(bill)

        revaluation.action_cancel()
        reversal_entry = revaluation.reversal_entry_id
        reversal_layer_ids = reversal_entry.stock_valuation_layer_ids.ids
        revaluation.action_cancel()

        self.assertEqual(revaluation.reversal_entry_id, reversal_entry)
        self.assertEqual(
            revaluation.reversal_entry_id.stock_valuation_layer_ids.ids,
            reversal_layer_ids,
        )

    def test_bill_cancel_reverses_validated_revaluation(self):
        po, packing, packing_line = self._receive_purchase(self.product1, 10, 100)
        bill = self._post_bill(po, packing, packing_line, 10, 300)
        revaluation = self._validate_revaluation(bill)

        bill.button_cancel()

        self.assertEqual(bill.state, "cancel")
        self.assertFalse(bill.purchase_stock_revaluation_id)
        self.assertEqual(revaluation.state, "cancel")
        self.assertEqual(revaluation.reversal_entry_id.state, "posted")
        self.assertTrue(revaluation.reversal_entry_id.stock_valuation_layer_ids)

    def test_manual_bill_reset_reverses_entry_without_valuation_layer(self):
        po, packing, packing_line = self._receive_purchase(self.product1, 10, 100)
        bill = self._post_bill(po, packing, packing_line, 10, 300)
        revaluation = bill.purchase_stock_revaluation_id
        revaluation.mode = "manual"
        revaluation.action_recompute()
        revaluation.action_submit()
        revaluation.action_validate()
        original_entry = revaluation.entry_id

        self.assertFalse(original_entry.stock_valuation_layer_ids)

        bill.button_draft()

        self.assertEqual(bill.state, "draft")
        self.assertEqual(revaluation.state, "cancel")
        self.assertEqual(original_entry.state, "posted")
        self.assertEqual(revaluation.reversal_entry_id.state, "posted")
        self.assertFalse(revaluation.reversal_entry_id.stock_valuation_layer_ids)
        self.assertEqual(
            sum(original_entry.line_ids.mapped("debit")),
            sum(revaluation.reversal_entry_id.line_ids.mapped("credit")),
        )
        self.assertEqual(
            sum(original_entry.line_ids.mapped("credit")),
            sum(revaluation.reversal_entry_id.line_ids.mapped("debit")),
        )
