from datetime import date

from odoo.tests import TransactionCase, tagged


@tagged('post_install', '-at_install')
class TestRevaluationExchangeRate(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.handler = cls.env[
            'account.multicurrency.revaluation.report.handler'
        ]
        cls.currency = cls.env['res.currency'].create({
            'name': 'XRT',
            'symbol': 'XRT',
            'rounding': 0.01,
            'active': True,
        })
        cls.env['res.currency.rate'].create([
            {
                'currency_id': cls.currency.id,
                'company_id': cls.env.company.root_id.id,
                'name': date(2026, 8, 15),
                'rate': 0.25,
            },
            {
                'currency_id': cls.currency.id,
                'company_id': cls.env.company.root_id.id,
                'name': date(2026, 8, 30),
                'rate': 0.20,
            },
        ])

    def test_exact_date_rate_has_priority(self):
        rate_data = self.handler._get_system_currency_rate_data(
            self.currency | self.env.company.currency_id,
            self.env.company,
            date(2026, 8, 15),
        )[self.currency.id]

        self.assertEqual(rate_data['rate'], 0.25)
        self.assertEqual(rate_data['rate_date'], '2026-08-15')
        self.assertEqual(rate_data['rate_source'], 'exact')

    def test_latest_month_end_rate_is_used_when_exact_rate_is_missing(self):
        rate_data = self.handler._get_system_currency_rate_data(
            self.currency | self.env.company.currency_id,
            self.env.company,
            date(2026, 8, 16),
        )[self.currency.id]

        self.assertEqual(rate_data['rate'], 0.20)
        self.assertEqual(rate_data['rate_date'], '2026-08-30')
        self.assertEqual(rate_data['rate_source'], 'month_end_fallback')

    def test_missing_rate_uses_non_blocking_odoo_default(self):
        missing_currency = self.env['res.currency'].create({
            'name': 'XMR',
            'symbol': 'XMR',
            'rounding': 0.01,
            'active': True,
        })

        rate_data = self.handler._get_system_currency_rate_data(
            missing_currency | self.env.company.currency_id,
            self.env.company,
            date(2026, 8, 16),
        )[missing_currency.id]

        self.assertEqual(rate_data['rate'], 1.0)
        self.assertFalse(rate_data['rate_date'])
        self.assertEqual(rate_data['rate_source'], 'odoo_default')

    def test_manual_rate_is_kept_only_for_the_same_as_of_date(self):
        system_rate_data = self.handler._get_system_currency_rate_data(
            self.currency | self.env.company.currency_id,
            self.env.company,
            date(2026, 8, 15),
        )
        previous_options = {
            'currency_rate_as_of_date': '2026-08-15',
            'currency_rates': {
                str(self.currency.id): {'rate': 0.30},
            },
        }

        same_date_options = self.handler._build_currency_rate_options(
            self.currency,
            system_rate_data,
            previous_options,
            date(2026, 8, 15),
        )
        changed_date_system_rate_data = (
            self.handler._get_system_currency_rate_data(
                self.currency | self.env.company.currency_id,
                self.env.company,
                date(2026, 8, 16),
            )
        )
        changed_date_options = self.handler._build_currency_rate_options(
            self.currency,
            changed_date_system_rate_data,
            previous_options,
            date(2026, 8, 16),
        )

        self.assertEqual(
            same_date_options[str(self.currency.id)]['rate_source'],
            'manual',
        )
        self.assertEqual(same_date_options[str(self.currency.id)]['rate'], 0.30)
        self.assertNotEqual(
            changed_date_options[str(self.currency.id)]['rate_source'],
            'manual',
        )
        self.assertEqual(changed_date_options[str(self.currency.id)]['rate'], 0.20)
