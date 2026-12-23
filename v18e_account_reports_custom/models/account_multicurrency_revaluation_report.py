from odoo import _, fields, models
from odoo.tools import SQL, date_utils, float_is_zero, format_date


class MulticurrencyRevaluationReportHandler(models.AbstractModel):
    _inherit = 'account.multicurrency.revaluation.report.handler'

    def _get_relevant_currency_ids(self, report, options, candidate_currency_ids):
        company_currency = self.env.company.currency_id
        domain = report._get_options_domain(options, 'strict_range') + [
            ('currency_id', '!=', False),
            ('currency_id', '!=', company_currency.id),
            ('currency_id', 'in', list(candidate_currency_ids)),
        ]
        currency_groups = self.env['account.move.line']._read_group(
            domain,
            groupby=['currency_id'],
            aggregates=[],
        )
        return {currency.id for currency, in currency_groups}

    def _get_system_currency_rate_data(self, currencies, company, as_of_date):
        """Return normalized rates and their effective source dates.

        An exact as-of-date rate has priority. When it does not exist, the latest
        available rate up to the last day of that month is selected.
        """
        if not currencies:
            return {}

        month_end = date_utils.end_of(as_of_date, 'month')
        company_root_id = company.root_id.id
        query = SQL(
            """
            SELECT DISTINCT ON (currency_id)
                   currency_id,
                   rate,
                   name
             FROM res_currency_rate
             WHERE currency_id IN %s
               AND name <= %s
               AND (company_id IS NULL OR company_id = %s)
          ORDER BY currency_id,
                   CASE WHEN name = %s THEN 0 ELSE 1 END,
                   name DESC,
                   CASE WHEN company_id = %s THEN 0 ELSE 1 END
            """,
            tuple(currencies.ids),
            month_end,
            company_root_id,
            as_of_date,
            company_root_id,
        )
        rate_rows = {
            currency_id: {
                'raw_rate': rate,
                'rate_date': rate_date,
            }
            for currency_id, rate, rate_date in self.env.execute_query(query)
        }

        company_currency = company.currency_id
        foreign_currencies = currencies - company_currency
        company_rate = rate_rows.get(
            company_currency.id,
            {'raw_rate': 1.0},
        )['raw_rate']
        rate_data = {}
        for currency in foreign_currencies:
            currency_rate_data = rate_rows.get(currency.id)
            if not currency_rate_data:
                rate_data[currency.id] = {
                    'rate': 1.0,
                    'rate_date': False,
                    'rate_date_display': _('Odoo Default'),
                    'rate_source': 'odoo_default',
                }
                continue
            rate_date = currency_rate_data['rate_date']
            rate_data[currency.id] = {
                'rate': currency_rate_data['raw_rate'] / company_rate,
                'rate_date': fields.Date.to_string(rate_date),
                'rate_date_display': format_date(self.env, rate_date),
                'rate_source': (
                    'exact' if rate_date == as_of_date else 'month_end_fallback'
                ),
            }
        return rate_data

    def _build_currency_rate_options(
        self,
        currencies,
        system_rate_data,
        previous_options,
        as_of_date,
    ):
        previous_options = previous_options or {}
        as_of_date_string = fields.Date.to_string(as_of_date)
        preserve_manual_rates = (
            previous_options.get('currency_rate_as_of_date') == as_of_date_string
        )
        previous_rates = (
            previous_options.get('currency_rates', {})
            if preserve_manual_rates
            else {}
        )

        currency_rate_options = {}
        for currency in currencies:
            system_rate = system_rate_data[currency.id]['rate']
            previous_rate = previous_rates.get(str(currency.id), {}).get('rate')
            is_manual = False
            if previous_rate:
                previous_rate = float(previous_rate)
                is_manual = not float_is_zero(previous_rate - system_rate, 20)

            if is_manual:
                rate = previous_rate
                rate_source = 'manual'
                rate_date = False
                rate_date_display = _('Manual')
            else:
                rate = system_rate
                rate_source = system_rate_data[currency.id]['rate_source']
                rate_date = system_rate_data[currency.id]['rate_date']
                rate_date_display = system_rate_data[currency.id]['rate_date_display']

            currency_rate_options[str(currency.id)] = {
                'currency_id': currency.id,
                'currency_name': currency.name,
                'currency_main': self.env.company.currency_id.name,
                'rate': rate,
                'rate_source': rate_source,
                'rate_date': rate_date,
                'rate_date_display': rate_date_display,
            }

        return currency_rate_options

    def _custom_options_initializer(self, report, options, previous_options):
        super()._custom_options_initializer(report, options, previous_options)

        as_of_date = fields.Date.to_date(options['date']['date_to'])
        default_currency_rates = options['currency_rates']
        candidate_currency_ids = {
            int(currency_id) for currency_id in default_currency_rates
        }
        relevant_currency_ids = self._get_relevant_currency_ids(
            report,
            options,
            candidate_currency_ids,
        )
        # IDs returned by _read_group are guaranteed to reference existing
        # currencies, so browsing them directly avoids an extra existence query.
        currencies = self.env['res.currency'].browse(relevant_currency_ids)
        currencies |= self.env.company.currency_id
        system_rate_data = self._get_system_currency_rate_data(
            currencies,
            self.env.company,
            as_of_date,
        )
        foreign_currencies = currencies - self.env.company.currency_id
        relevant_currency_rates = self._build_currency_rate_options(
            foreign_currencies,
            system_rate_data,
            previous_options,
            as_of_date,
        )
        # Keep Odoo's standard dropdown complete while applying the custom
        # rate-date selection only to currencies used by the report.
        options['currency_rates'] = {
            currency_id: (
                relevant_currency_rates[currency_id]
                if currency_id in relevant_currency_rates
                else rate_data
            )
            for currency_id, rate_data in default_currency_rates.items()
        }
        options['currency_rate_as_of_date'] = fields.Date.to_string(as_of_date)
        options['custom_rate'] = any(
            rate_data.get('rate_source') == 'manual'
            for rate_data in options['currency_rates'].values()
        )

    def _get_rate_source_label(self, rate_data):
        if rate_data['rate_source'] == 'manual':
            return _('Rate Source: Manual')
        return _('Rate Date: %s', rate_data['rate_date_display'])

    def _custom_line_postprocessor(self, report, options, lines):
        lines = super()._custom_line_postprocessor(report, options, lines)
        for line in lines:
            if line.get('cur_revaluation_line_model') != 'res.currency':
                continue
            currency_id = report._get_res_id_from_line_id(line['id'], 'res.currency')
            rate_data = options['currency_rates'].get(str(currency_id))
            if rate_data:
                line['name'] = '%s — %s' % (
                    line['name'],
                    self._get_rate_source_label(rate_data),
                )
        return lines
