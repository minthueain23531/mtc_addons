from unittest.mock import patch

from odoo import models
from odoo.tools import SQL


class MulticurrencyRevaluationReportHandler(models.AbstractModel):
    _inherit = 'account.multicurrency.revaluation.report.handler'

    _DEFAULT_ACCOUNT_TYPES = ('asset_receivable', 'liability_payable')
    _ACCOUNT_TYPE_SQL_CONDITIONS = (
        "account.account_type IN ('asset_receivable', 'liability_payable')",
        (
            "account.account_type IN ('asset_receivable', 'liability_payable', "
            "'asset_cash')"
        ),
    )

    def _get_revaluation_account_types(self, report):
        account_types = report._get_effective_multi_account_type_selection_ids().mapped(
            'value'
        )
        return tuple(account_types) or self._DEFAULT_ACCOUNT_TYPES

    def _custom_options_initializer(self, report, options, previous_options):
        super()._custom_options_initializer(report, options, previous_options)

        account_types = self._get_revaluation_account_types(report)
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

    @classmethod
    def _replace_account_type_conditions(cls, query_code, query_params, account_types):
        replacement = 'account.account_type = ANY(%s)'

        for condition in cls._ACCOUNT_TYPE_SQL_CONDITIONS:
            search_from = 0
            while True:
                condition_position = query_code.find(condition, search_from)
                if condition_position < 0:
                    break

                parameter_position = query_code[:condition_position].count('%s')
                query_code = (
                    query_code[:condition_position]
                    + replacement
                    + query_code[condition_position + len(condition):]
                )
                query_params.insert(parameter_position, list(account_types))
                search_from = condition_position + len(replacement)

        return query_code, query_params

    def _multi_currency_revaluation_get_custom_lines(
        self,
        options,
        line_code,
        current_groupby,
        next_groupby,
        offset=0,
        limit=None,
    ):
        cursor_class = type(self._cr)
        original_execute = cursor_class.execute
        report = self.env['account.report'].browse(options['report_id'])
        account_types = self._get_revaluation_account_types(report)

        def execute_with_dynamic_account_types(
            cursor,
            query,
            params=None,
            log_exceptions=True,
        ):
            if cursor is self._cr:
                if isinstance(query, SQL):
                    query_code, query_params = self._replace_account_type_conditions(
                        query.code,
                        list(query.params),
                        account_types,
                    )
                    query = SQL(query_code, *query_params)
                elif isinstance(query, str):
                    query, params = self._replace_account_type_conditions(
                        query,
                        list(params or ()),
                        account_types,
                    )

            return original_execute(
                cursor,
                query,
                params=params,
                log_exceptions=log_exceptions,
            )

        with patch.object(
            cursor_class,
            'execute',
            execute_with_dynamic_account_types,
        ):
            return super()._multi_currency_revaluation_get_custom_lines(
                options,
                line_code,
                current_groupby,
                next_groupby,
                offset=offset,
                limit=limit,
            )
