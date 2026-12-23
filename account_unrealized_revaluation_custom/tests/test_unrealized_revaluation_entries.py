from datetime import date

from odoo import Command
from odoo.tests import TransactionCase, tagged


@tagged('post_install', '-at_install')
class TestUnrealizedRevaluationEntries(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company = cls.env.company
        cls.account_adjustment = cls._create_account('991001', 'Adjustment', 'asset_current')
        cls.account_source_debit = cls._create_account('991002', 'Source Debit', 'asset_current')
        cls.account_source_credit = cls._create_account(
            '991003',
            'Source Credit',
            'liability_current',
        )
        cls.account_asset = cls._create_account('991004', 'Valuation Asset', 'asset_current')
        cls.account_liability = cls._create_account(
            '991005',
            'Valuation Liability',
            'liability_current',
        )
        cls.account_loss = cls._create_account('991006', 'Exchange Loss', 'expense')
        cls.account_gain = cls._create_account('991007', 'Exchange Gain', 'income')
        cls.journal = cls.env['account.journal'].create({
            'name': 'Test Revaluation Journal',
            'code': 'TRVJ',
            'type': 'general',
            'company_id': cls.company.id,
            'default_account_id': cls.account_adjustment.id,
        })
        cls.company.write({
            'exchange_valuation_asset_account_id': cls.account_asset.id,
            'exchange_valuation_liability_account_id': cls.account_liability.id,
            'unrealized_exchange_loss_account_id': cls.account_loss.id,
            'unrealized_exchange_gain_account_id': cls.account_gain.id,
        })

    @classmethod
    def _create_account(cls, code, name, account_type):
        return cls.env['account.account'].create({
            'code': code,
            'name': name,
            'account_type': account_type,
            'company_ids': [Command.set(cls.company.ids)],
        })

    def _create_source_move(self):
        return self.env['account.move'].create({
            'ref': 'Test unrealized revaluation',
            'move_type': 'entry',
            'journal_id': self.journal.id,
            'date': date(2027, 3, 31),
            'company_id': self.company.id,
            'is_unrealized_revaluation_source': True,
            'line_ids': [
                Command.create({
                    'name': 'Debit source',
                    'account_id': self.account_source_debit.id,
                    'debit': 500.0,
                    'credit': 0.0,
                }),
                Command.create({
                    'name': 'Adjustment credit',
                    'account_id': self.account_adjustment.id,
                    'debit': 0.0,
                    'credit': 500.0,
                }),
                Command.create({
                    'name': 'Adjustment debit',
                    'account_id': self.account_adjustment.id,
                    'debit': 700.0,
                    'credit': 0.0,
                }),
                Command.create({
                    'name': 'Credit source',
                    'account_id': self.account_source_credit.id,
                    'debit': 0.0,
                    'credit': 700.0,
                }),
            ],
        })

    def _create_wizard(self):
        return self.env['account.multicurrency.revaluation.wizard'].new({
            'company_id': self.company.id,
            'journal_id': self.journal.id,
            'date': date(2027, 3, 31),
            'reversal_date': date(2027, 4, 1),
            'expense_provision_account_id': self.account_adjustment.id,
            'income_provision_account_id': self.account_adjustment.id,
        })

    def _create_adjustment_balance_move(self, move_date, balance):
        move = self.env['account.move'].create({
            'ref': 'Test adjustment account opening balance',
            'move_type': 'entry',
            'journal_id': self.journal.id,
            'date': move_date,
            'company_id': self.company.id,
            'line_ids': [
                Command.create({
                    'name': 'Adjustment account balance',
                    'account_id': self.account_adjustment.id,
                    'debit': balance if balance > 0.0 else 0.0,
                    'credit': -balance if balance < 0.0 else 0.0,
                }),
                Command.create({
                    'name': 'Opening balance counterpart',
                    'account_id': self.account_source_credit.id,
                    'debit': -balance if balance < 0.0 else 0.0,
                    'credit': balance if balance > 0.0 else 0.0,
                }),
            ],
        })
        move.action_post()
        return move

    def test_custom_entry_amounts_links_and_state_sync(self):
        wizard = self._create_wizard()
        source_move = self._create_source_move()

        valuation_transfer = self.env['account.move'].create(
            wizard._prepare_valuation_transfer_vals(source_move, self.account_adjustment)
        )
        profit_loss_transfer = self.env['account.move'].create(
            wizard._prepare_profit_loss_transfer_vals(
                source_move,
                valuation_transfer,
                self.account_adjustment,
            )
        )
        custom_reversal = self.env['account.move'].create(
            wizard._prepare_custom_reversal_vals(
                source_move,
                valuation_transfer,
                self.account_adjustment,
            )
        )

        self.assertEqual(valuation_transfer.unrealized_revaluation_source_move_id, source_move)
        self.assertEqual(profit_loss_transfer.unrealized_revaluation_source_move_id, source_move)
        self.assertEqual(custom_reversal.unrealized_revaluation_source_move_id, source_move)
        self.assertEqual(custom_reversal.reversed_entry_id, source_move)

        valuation_balances = {
            line.account_id: line.balance
            for line in valuation_transfer.line_ids
        }
        self.assertEqual(valuation_balances[self.account_source_debit], -500.0)
        self.assertEqual(valuation_balances[self.account_source_credit], 700.0)
        self.assertEqual(valuation_balances[self.account_asset], 500.0)
        self.assertEqual(valuation_balances[self.account_liability], -700.0)

        profit_loss_balances = {
            line.account_id: line.balance
            for line in profit_loss_transfer.line_ids
        }
        self.assertEqual(profit_loss_balances[self.account_loss], 200.0)
        self.assertEqual(profit_loss_balances[self.account_adjustment], -200.0)

        reversal_balances = {
            line.account_id: line.balance
            for line in custom_reversal.line_ids
        }
        self.assertEqual(reversal_balances[self.account_asset], -500.0)
        self.assertEqual(reversal_balances[self.account_liability], 700.0)
        self.assertEqual(reversal_balances[self.account_adjustment], -200.0)

        source_move.action_post()
        self.assertEqual(valuation_transfer.state, 'posted')
        self.assertEqual(profit_loss_transfer.state, 'posted')

        source_move.button_draft()
        self.assertEqual(valuation_transfer.state, 'draft')
        self.assertEqual(profit_loss_transfer.state, 'draft')

        source_move.button_cancel()
        self.assertEqual(valuation_transfer.state, 'cancel')
        self.assertEqual(profit_loss_transfer.state, 'cancel')

    def test_profit_loss_transfer_uses_gain_account_for_negative_source_balance(self):
        wizard = self._create_wizard()
        source_move = self.env['account.move'].create({
            'ref': 'Test unrealized gain',
            'move_type': 'entry',
            'journal_id': self.journal.id,
            'date': date(2027, 3, 31),
            'company_id': self.company.id,
            'is_unrealized_revaluation_source': True,
            'line_ids': [
                Command.create({
                    'name': 'Debit source',
                    'account_id': self.account_source_debit.id,
                    'debit': 700.0,
                    'credit': 0.0,
                }),
                Command.create({
                    'name': 'Adjustment credit',
                    'account_id': self.account_adjustment.id,
                    'debit': 0.0,
                    'credit': 700.0,
                }),
                Command.create({
                    'name': 'Adjustment debit',
                    'account_id': self.account_adjustment.id,
                    'debit': 500.0,
                    'credit': 0.0,
                }),
                Command.create({
                    'name': 'Credit source',
                    'account_id': self.account_source_credit.id,
                    'debit': 0.0,
                    'credit': 500.0,
                }),
            ],
        })

        valuation_transfer = self.env['account.move'].create(
            wizard._prepare_valuation_transfer_vals(source_move, self.account_adjustment)
        )
        profit_loss_transfer = self.env['account.move'].create(
            wizard._prepare_profit_loss_transfer_vals(
                source_move,
                valuation_transfer,
                self.account_adjustment,
            )
        )
        balances = {
            line.account_id: line.balance
            for line in profit_loss_transfer.line_ids
        }
        self.assertEqual(balances[self.account_adjustment], 200.0)
        self.assertEqual(balances[self.account_gain], -200.0)

    def test_profit_loss_transfer_includes_adjustment_account_opening_balance(self):
        self._create_adjustment_balance_move(date(2027, 3, 30), 100.0)
        wizard = self._create_wizard()
        source_move = self._create_source_move()
        valuation_transfer = self.env['account.move'].create(
            wizard._prepare_valuation_transfer_vals(
                source_move,
                self.account_adjustment,
            )
        )

        profit_loss_vals = wizard._prepare_profit_loss_transfer_vals(
            source_move,
            valuation_transfer,
            self.account_adjustment,
        )
        profit_loss_transfer = self.env['account.move'].create(profit_loss_vals)
        balances = {
            line.account_id: line.balance
            for line in profit_loss_transfer.line_ids
        }

        self.assertEqual(balances[self.account_loss], 300.0)
        self.assertEqual(balances[self.account_adjustment], -300.0)

    def test_profit_loss_transfer_excludes_wizard_date_from_opening_balance(self):
        self._create_adjustment_balance_move(date(2027, 3, 31), 100.0)
        wizard = self._create_wizard()
        source_move = self._create_source_move()
        valuation_transfer = self.env['account.move'].create(
            wizard._prepare_valuation_transfer_vals(
                source_move,
                self.account_adjustment,
            )
        )

        profit_loss_vals = wizard._prepare_profit_loss_transfer_vals(
            source_move,
            valuation_transfer,
            self.account_adjustment,
        )
        profit_loss_transfer = self.env['account.move'].create(profit_loss_vals)
        balances = {
            line.account_id: line.balance
            for line in profit_loss_transfer.line_ids
        }

        self.assertEqual(balances[self.account_loss], 200.0)
        self.assertEqual(balances[self.account_adjustment], -200.0)

    def test_profit_loss_transfer_skips_zero_balance_after_opening(self):
        self._create_adjustment_balance_move(date(2027, 3, 30), -200.0)
        wizard = self._create_wizard()
        source_move = self._create_source_move()
        valuation_transfer = self.env['account.move'].create(
            wizard._prepare_valuation_transfer_vals(
                source_move,
                self.account_adjustment,
            )
        )

        profit_loss_vals = wizard._prepare_profit_loss_transfer_vals(
            source_move,
            valuation_transfer,
            self.account_adjustment,
        )

        self.assertFalse(profit_loss_vals)

    def test_valuation_transfer_nets_lines_by_account_type(self):
        account_asset_credit = self._create_account(
            '991008',
            'Asset Credit',
            'asset_current',
        )
        account_liability_debit = self._create_account(
            '991009',
            'Liability Debit',
            'liability_current',
        )
        wizard = self._create_wizard()
        source_move = self.env['account.move'].create({
            'ref': 'Test account-type netting',
            'move_type': 'entry',
            'journal_id': self.journal.id,
            'date': date(2027, 3, 31),
            'company_id': self.company.id,
            'is_unrealized_revaluation_source': True,
            'line_ids': [
                Command.create({
                    'name': 'Asset debit',
                    'account_id': self.account_source_debit.id,
                    'debit': 700.0,
                    'credit': 0.0,
                }),
                Command.create({
                    'name': 'Adjustment credit for asset',
                    'account_id': self.account_adjustment.id,
                    'debit': 0.0,
                    'credit': 700.0,
                }),
                Command.create({
                    'name': 'Asset credit',
                    'account_id': account_asset_credit.id,
                    'debit': 0.0,
                    'credit': 200.0,
                }),
                Command.create({
                    'name': 'Adjustment debit for asset',
                    'account_id': self.account_adjustment.id,
                    'debit': 200.0,
                    'credit': 0.0,
                }),
                Command.create({
                    'name': 'Liability debit',
                    'account_id': account_liability_debit.id,
                    'debit': 300.0,
                    'credit': 0.0,
                }),
                Command.create({
                    'name': 'Adjustment credit for liability',
                    'account_id': self.account_adjustment.id,
                    'debit': 0.0,
                    'credit': 300.0,
                }),
                Command.create({
                    'name': 'Liability credit',
                    'account_id': self.account_source_credit.id,
                    'debit': 0.0,
                    'credit': 100.0,
                }),
                Command.create({
                    'name': 'Adjustment debit for liability',
                    'account_id': self.account_adjustment.id,
                    'debit': 100.0,
                    'credit': 0.0,
                }),
            ],
        })

        valuation_transfer = self.env['account.move'].create(
            wizard._prepare_valuation_transfer_vals(
                source_move,
                self.account_adjustment,
            )
        )
        valuation_balances = {
            line.account_id: line.balance
            for line in valuation_transfer.line_ids
        }

        self.assertEqual(len(valuation_transfer.line_ids), 6)
        self.assertEqual(valuation_balances[self.account_source_debit], -700.0)
        self.assertEqual(valuation_balances[account_asset_credit], 200.0)
        self.assertEqual(valuation_balances[account_liability_debit], -300.0)
        self.assertEqual(valuation_balances[self.account_source_credit], 100.0)
        self.assertEqual(valuation_balances[self.account_asset], 500.0)
        self.assertEqual(valuation_balances[self.account_liability], 200.0)

        profit_loss_transfer = self.env['account.move'].create(
            wizard._prepare_profit_loss_transfer_vals(
                source_move,
                valuation_transfer,
                self.account_adjustment,
            )
        )
        profit_loss_balances = {
            line.account_id: line.balance
            for line in profit_loss_transfer.line_ids
        }
        self.assertEqual(profit_loss_balances[self.account_adjustment], 700.0)
        self.assertEqual(profit_loss_balances[self.account_gain], -700.0)

    def test_profit_loss_transfer_uses_source_aa_balance_with_opening(self):
        self._create_adjustment_balance_move(date(2027, 3, 30), -5000.0)
        wizard = self._create_wizard()
        source_move = self.env['account.move'].create({
            'ref': 'Test client source AA balance',
            'move_type': 'entry',
            'journal_id': self.journal.id,
            'date': date(2027, 3, 31),
            'company_id': self.company.id,
            'is_unrealized_revaluation_source': True,
            'line_ids': [
                Command.create({
                    'name': 'Receivable debit',
                    'account_id': self.account_source_debit.id,
                    'debit': 25000.0,
                    'credit': 0.0,
                }),
                Command.create({
                    'name': 'AA credit',
                    'account_id': self.account_adjustment.id,
                    'debit': 0.0,
                    'credit': 25000.0,
                }),
                Command.create({
                    'name': 'Payable credit',
                    'account_id': self.account_source_credit.id,
                    'debit': 0.0,
                    'credit': 10000.0,
                }),
                Command.create({
                    'name': 'AA debit',
                    'account_id': self.account_adjustment.id,
                    'debit': 10000.0,
                    'credit': 0.0,
                }),
            ],
        })
        valuation_transfer = self.env['account.move'].create(
            wizard._prepare_valuation_transfer_vals(
                source_move,
                self.account_adjustment,
            )
        )

        profit_loss_transfer = self.env['account.move'].create(
            wizard._prepare_profit_loss_transfer_vals(
                source_move,
                valuation_transfer,
                self.account_adjustment,
            )
        )
        balances = {
            line.account_id: line.balance
            for line in profit_loss_transfer.line_ids
        }

        self.assertEqual(balances[self.account_adjustment], 20000.0)
        self.assertEqual(balances[self.account_gain], -20000.0)
