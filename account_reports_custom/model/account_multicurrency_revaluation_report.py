from unittest.mock import patch

from odoo import models
from odoo.tools import SQL


class MulticurrencyRevaluationReportCustomHandler(models.AbstractModel):
    _inherit = 'account.multicurrency.revaluation.report.handler'

    _DEFAULT_ACCOUNT_TYPES = ('asset_receivable', 'liability_payable')
    _ACCOUNT_TYPE_SQL_CONDITION = (
        "account.account_type IN ('asset_receivable', 'liability_payable')"
    )

    def _get_multicurrency_revaluation_account_types(self, options):
        report = self.env['account.report'].browse(options['report_id'])
        account_types = report._get_effective_multi_account_type_selection_ids().mapped('value')
        return tuple(account_types) or self._DEFAULT_ACCOUNT_TYPES

    def _custom_options_initializer(self, report, options, previous_options):
        super()._custom_options_initializer(report, options, previous_options)

        account_types = self._get_multicurrency_revaluation_account_types(options)
        options['account_filter_types'] = list(account_types)

        previous_account_ids = [
            account_id
            for account_id in (previous_options or {}).get('account_ids', [])
            if isinstance(account_id, int)
        ]
        selected_accounts = self.env['account.account']
        if previous_account_ids:
            selected_accounts = selected_accounts.search([
                ('id', 'in', previous_account_ids),
                ('account_type', 'in', account_types),
                ('deprecated', '=', False),
            ])
        options['account_ids'] = selected_accounts.ids

    @staticmethod
    def _replace_account_type_condition(query_code, query_params, account_types):
        replacement = 'account.account_type = ANY(%s)'
        search_from = 0

        while True:
            condition_position = query_code.find(
                MulticurrencyRevaluationReportCustomHandler._ACCOUNT_TYPE_SQL_CONDITION,
                search_from,
            )
            if condition_position < 0:
                break

            parameter_position = query_code[:condition_position].count('%s')
            query_code = (
                query_code[:condition_position]
                + replacement
                + query_code[
                    condition_position
                    + len(MulticurrencyRevaluationReportCustomHandler._ACCOUNT_TYPE_SQL_CONDITION):
                ]
            )
            query_params.insert(parameter_position, list(account_types))
            search_from = condition_position + len(replacement)

        return query_code, query_params

    def _multi_currency_revaluation_get_custom_lines(
        self, options, line_code, current_groupby, next_groupby, offset=0, limit=None
    ):
        cursor_class = type(self._cr)
        original_execute = cursor_class.execute
        account_types = self._get_multicurrency_revaluation_account_types(options)

        def execute_with_dynamic_account_types(cr, query, params=None, log_exceptions=True):
            if cr is self._cr:
                if isinstance(query, SQL):
                    query_code, query_params = self._replace_account_type_condition(
                        query.code,
                        query.params,
                        account_types,
                    )
                    query = SQL(
                        query_code,
                        *query_params,
                    )
                elif isinstance(query, str):
                    query, params = self._replace_account_type_condition(
                        query,
                        list(params or ()),
                        account_types,
                    )

            return original_execute(cr, query, params=params, log_exceptions=log_exceptions)

        with patch.object(cursor_class, 'execute', execute_with_dynamic_account_types):
            result = super()._multi_currency_revaluation_get_custom_lines(
                options,
                line_code,
                current_groupby,
                next_groupby,
                offset=offset,
                limit=limit,
            )

        return self._add_partner_name_to_revaluation_lines(result, current_groupby)

    def _add_partner_name_to_revaluation_lines(self, result, current_groupby):
        if isinstance(result, dict):
            result.setdefault('partner_name', None)
            return result

        if current_groupby != 'id':
            for _grouping_key, values in result:
                values.setdefault('partner_name', None)
            return result

        move_line_ids = [grouping_key for grouping_key, _values in result if grouping_key]
        partner_names_by_line_id = {
            line.id: line.partner_id.display_name or ''
            for line in self.env['account.move.line'].browse(move_line_ids)
        }

        for grouping_key, values in result:
            values['partner_name'] = partner_names_by_line_id.get(grouping_key) or ''
        return result
