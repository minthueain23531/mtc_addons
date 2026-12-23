from odoo import Command, _, api, models
from odoo.exceptions import UserError
from odoo.tools import format_date


class MulticurrencyRevaluationWizard(models.TransientModel):
    _inherit = 'account.multicurrency.revaluation.wizard'

    @api.depends('company_id', 'journal_id')
    def _compute_accounting_values(self):
        super()._compute_accounting_values()
        for wizard in self:
            default_account = wizard.journal_id.default_account_id
            wizard.expense_provision_account_id = default_account
            wizard.income_provision_account_id = default_account

    @api.onchange('journal_id')
    def _onchange_journal_id_set_provision_accounts(self):
        for wizard in self:
            default_account = wizard.journal_id.default_account_id
            wizard.expense_provision_account_id = default_account
            wizard.income_provision_account_id = default_account

    def _validate_custom_revaluation_configuration(self):
        self.ensure_one()
        company = self.company_id
        account_fields = (
            ('exchange_valuation_asset_account_id', _('Exchange Valuation Asset Account')),
            ('exchange_valuation_liability_account_id', _('Exchange Valuation Liability Account')),
            ('unrealized_exchange_loss_account_id', _('Unrealized Exchange Loss Account')),
            ('unrealized_exchange_gain_account_id', _('Unrealized Exchange Gain Account')),
        )
        missing_labels = [label for field_name, label in account_fields if not company[field_name]]
        if not self.journal_id.default_account_id:
            missing_labels.append(_('Default Account on the selected journal'))
        if missing_labels:
            raise UserError(
                _('Please configure the following accounts before creating the entry:\n- %s')
                % '\n- '.join(missing_labels)
            )

        configured_accounts = self.journal_id.default_account_id
        configured_accounts |= company.exchange_valuation_asset_account_id
        configured_accounts |= company.exchange_valuation_liability_account_id
        configured_accounts |= company.unrealized_exchange_loss_account_id
        configured_accounts |= company.unrealized_exchange_gain_account_id
        if len(configured_accounts) != 5:
            raise UserError(
                _(
                    'The revaluation accounts and the journal default account '
                    'must be different.'
                )
            )

    @api.model
    def _prepare_reversed_source_line_vals(self, source_line):
        return {
            'name': source_line.name,
            'account_id': source_line.account_id.id,
            'partner_id': source_line.partner_id.id,
            'currency_id': source_line.currency_id.id,
            'amount_currency': -source_line.amount_currency,
            'debit': source_line.credit,
            'credit': source_line.debit,
            'analytic_distribution': source_line.analytic_distribution,
        }

    def _prepare_valuation_transfer_vals(self, source_move, adjustment_account):
        self.ensure_one()
        company = self.company_id
        source_lines = source_move.line_ids.filtered(
            lambda line: line.display_type == 'product' and line.account_id != adjustment_account
        )
        line_commands = []
        account_type_balances = {
            'asset': 0.0,
            'liability': 0.0,
        }
        for source_line in source_lines:
            reversed_line_vals = self._prepare_reversed_source_line_vals(source_line)
            line_commands.append(Command.create(reversed_line_vals))

            account_type = source_line.account_id.account_type
            if account_type.startswith('asset_'):
                account_group = 'asset'
            elif account_type.startswith('liability_'):
                account_group = 'liability'
            else:
                raise UserError(
                    _(
                        'Account %(account)s must have an asset or liability '
                        'account type for the custom revaluation transfer.',
                        account=source_line.account_id.display_name,
                    )
                )
            account_type_balances[account_group] += (
                reversed_line_vals['debit'] - reversed_line_vals['credit']
            )

        transfer_accounts = {
            'asset': company.exchange_valuation_asset_account_id,
            'liability': company.exchange_valuation_liability_account_id,
        }
        transfer_labels = {
            'asset': _('Exchange valuation asset transfer'),
            'liability': _('Exchange valuation liability transfer'),
        }
        for account_group in ('asset', 'liability'):
            transfer_balance = -account_type_balances[account_group]
            if company.currency_id.is_zero(transfer_balance):
                continue
            line_commands.append(Command.create({
                'name': transfer_labels[account_group],
                'account_id': transfer_accounts[account_group].id,
                'debit': transfer_balance if transfer_balance > 0.0 else 0.0,
                'credit': -transfer_balance if transfer_balance < 0.0 else 0.0,
            }))

        return {
            'ref': _('Custom valuation transfer for %s', source_move.ref),
            'move_type': 'entry',
            'journal_id': self.journal_id.id,
            'date': self.date,
            'company_id': company.id,
            'unrealized_revaluation_source_move_id': source_move.id,
            'unrealized_revaluation_entry_type': 'valuation_transfer',
            'line_ids': line_commands,
        }

    def _prepare_profit_loss_transfer_vals(
        self,
        source_move,
        _valuation_transfer,
        adjustment_account,
    ):
        self.ensure_one()
        company = self.company_id
        source_adjustment_balance = sum(
            source_move.line_ids.filtered(
                lambda line: (
                    line.display_type == 'product'
                    and line.account_id == adjustment_account
                )
            ).mapped('balance')
        )
        opening_balance = self._get_adjustment_account_opening_balance(
            adjustment_account
        )
        profit_loss_balance = source_adjustment_balance + opening_balance
        if company.currency_id.is_zero(profit_loss_balance):
            return False

        amount = abs(profit_loss_balance)
        if profit_loss_balance > 0.0:
            line_vals = [
                {
                    'name': _('Net unrealized exchange loss'),
                    'account_id': company.unrealized_exchange_loss_account_id.id,
                    'debit': amount,
                    'credit': 0.0,
                },
                {
                    'name': _('Net unrealized exchange loss'),
                    'account_id': adjustment_account.id,
                    'debit': 0.0,
                    'credit': amount,
                },
            ]
        else:
            line_vals = [
                {
                    'name': _('Net unrealized exchange gain'),
                    'account_id': company.unrealized_exchange_gain_account_id.id,
                    'debit': 0.0,
                    'credit': amount,
                },
                {
                    'name': _('Net unrealized exchange gain'),
                    'account_id': adjustment_account.id,
                    'debit': amount,
                    'credit': 0.0,
                },
            ]

        return {
            'ref': _('Custom profit/loss transfer for %s', source_move.ref),
            'move_type': 'entry',
            'journal_id': self.journal_id.id,
            'date': self.date,
            'company_id': company.id,
            'unrealized_revaluation_source_move_id': source_move.id,
            'unrealized_revaluation_entry_type': 'profit_loss_transfer',
            'line_ids': [Command.create(line) for line in line_vals],
        }

    def _get_adjustment_account_opening_balance(self, adjustment_account):
        self.ensure_one()
        domain = [
            ('account_id', '=', adjustment_account.id),
            ('company_id', '=', self.company_id.id),
            ('date', '<', self.date),
            ('parent_state', '=', 'posted'),
        ]
        [(opening_balance,)] = self.env['account.move.line'].with_company(
            self.company_id
        )._read_group(domain, aggregates=['balance:sum'])
        return opening_balance

    def _prepare_custom_reversal_vals(
        self,
        source_move,
        valuation_transfer,
        adjustment_account,
    ):
        self.ensure_one()
        company = self.company_id
        valuation_accounts = (
            company.exchange_valuation_asset_account_id
            | company.exchange_valuation_liability_account_id
        )
        transfer_lines = valuation_transfer.line_ids.filtered(
            lambda line: line.display_type == 'product' and line.account_id in valuation_accounts
        )
        line_vals = [
            self._prepare_reversed_source_line_vals(transfer_line)
            for transfer_line in transfer_lines
        ]
        debit_total = sum(line['debit'] for line in line_vals)
        credit_total = sum(line['credit'] for line in line_vals)
        difference = debit_total - credit_total
        if not company.currency_id.is_zero(difference):
            line_vals.append({
                'name': _('Custom unrealized revaluation reversal balance'),
                'account_id': adjustment_account.id,
                'debit': -difference if difference < 0.0 else 0.0,
                'credit': difference if difference > 0.0 else 0.0,
            })

        return {
            'ref': _('Reversal of: %s', source_move.ref),
            'move_type': 'entry',
            'journal_id': self.journal_id.id,
            'date': self.reversal_date,
            'company_id': company.id,
            'reversed_entry_id': source_move.id,
            'unrealized_revaluation_source_move_id': source_move.id,
            'unrealized_revaluation_entry_type': 'custom_reversal',
            'line_ids': [Command.create(line) for line in line_vals],
        }

    def create_entries(self):
        self.ensure_one()
        self._validate_custom_revaluation_configuration()
        move_vals = self._get_move_vals()
        if not move_vals['line_ids']:
            raise UserError(_('No provision needed was found.'))

        adjustment_account = self.journal_id.default_account_id
        move_vals.update({
            'company_id': self.company_id.id,
            'is_unrealized_revaluation_source': True,
        })
        source_move = self.env['account.move'].with_context(
            skip_invoice_sync=True
        ).create(move_vals)

        valuation_transfer = self.env['account.move'].create(
            self._prepare_valuation_transfer_vals(source_move, adjustment_account)
        )
        profit_loss_vals = self._prepare_profit_loss_transfer_vals(
            source_move,
            valuation_transfer,
            adjustment_account,
        )
        if profit_loss_vals:
            self.env['account.move'].create(profit_loss_vals)

        source_move.action_post()
        custom_reversal = self.env['account.move'].create(
            self._prepare_custom_reversal_vals(
                source_move,
                valuation_transfer,
                adjustment_account,
            )
        )
        custom_reversal.action_post()

        form = self.env.ref('account.view_move_form', False)
        context = self.env.context.copy()
        context.pop('id', '')
        return {
            'type': 'ir.actions.act_window',
            'res_model': 'account.move',
            'res_id': source_move.id,
            'view_mode': 'form',
            'view_id': form.id,
            'views': [(form.id, 'form')],
            'context': context,
        }
