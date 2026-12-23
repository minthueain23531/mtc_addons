# -*- coding: utf-8 -*-
from odoo import models, fields, api, _
from odoo.exceptions import UserError
from datetime import datetime, timedelta


class SalesTargetDataFetch(models.TransientModel):
    _name = 'sale.target.data.fetch'
    _description = 'Sales Target Data Fetch'


    def get_time_periods(self, from_date, to_date):
        """Calculate monthly time periods between from_date and to_date."""
        time_periods = []
        current_date = datetime.combine(from_date, datetime.min.time())
        to_date_dt = datetime.combine(to_date, datetime.min.time())  # Convert to_date to datetime.datetime
        while current_date < to_date_dt:  # Compare datetime.datetime objects
            if current_date.month == 12:
                next_date = datetime(current_date.year + 1, 1, 1)
            else:
                next_date = datetime(current_date.year, current_date.month + 1, 1)

            period_end = min(next_date - timedelta(days=1), to_date_dt)

            # Add the period to the list
            period_name = f"{current_date.strftime('%b%d')}-{period_end.strftime('%b%d')}"
            time_periods.append((period_name, current_date, period_end))

            # Move to the next period
            current_date = next_date
        return time_periods

    def get_data(self, company_id, from_date, to_date, sale_team_id, salesperson_id, product_ids, category_id):
        """Fetch data using ORM methods and aggregate sales amounts by product and period."""
        # Calculate dynamic time periods
        time_periods = self.get_time_periods(from_date, to_date)

        # Dictionary to store aggregated data by product and period
        product_data = {}

        # Iterate over time periods
        for period_name, period_start, period_end in time_periods:
            domain = [
                ('state', '=', 'sale'),
                ('date_order', '>=', period_start),
                ('date_order', '<=', period_end),
            ]

            # Apply filters based on user input
            if company_id:
                domain.append(('company_id', '=', company_id.id))
            if sale_team_id:
                domain.append(('team_id', '=', sale_team_id.id))
            if salesperson_id:
                domain.append(('employee_id', '=', salesperson_id.id))
            if product_ids:
                domain.append(('order_line.product_id', 'in', product_ids.ids))
            if category_id:
                domain.append(('order_line.product_id.categ_id', '=', category_id.id))

            # Search for sale orders in the current period
            sale_orders = self.env['sale.order'].search(domain)

            # Iterate over sale orders and lines
            for order in sale_orders:
                for line in order.order_line:
                    product_id = line.product_id.id
                    product_name = line.product_id.name
                    category_name = line.product_id.categ_id.name
                    sales_amount = line.price_subtotal
                    salesperson = order.employee_id.name
                    sale_team = order.team_id.name

                    # Fetch target amount for the product in the current period
                    target_line = self.env['sales.amount.target.product.line'].search([
                        ('category_id', '=', line.product_id.categ_id.id),
                        ('target_id.from_date', '<=', period_end.date()),
                        ('target_id.to_date', '>=', period_start.date()),
                        ('target_id.state', '=', 'confirm'),
                    ], limit=1)
                    target_amount = target_line.amount if target_line else 0.0

                    # Initialize product data if not already present
                    if product_id not in product_data:
                        product_data[product_id] = {
                            'product_name': product_name,
                            'category_name': category_name,
                            'salespersons': set(),
                            'sale_teams': set(),
                            'periods': {},
                        }

                    # Add salesperson and sale team
                    product_data[product_id]['salespersons'].add(salesperson)
                    product_data[product_id]['sale_teams'].add(sale_team)

                    # Initialize period data if not already present
                    if period_name not in product_data[product_id]['periods']:
                        product_data[product_id]['periods'][period_name] = {
                            'target_amount': target_amount,
                            'sales_amount': 0.0,
                        }

                    # Aggregate sales amounts for the period
                    product_data[product_id]['periods'][period_name]['sales_amount'] += sales_amount

        # Convert the dictionary to a list of results
        result = []
        for product_id, data in product_data.items():
            # Convert sets to comma-separated strings, ensuring all items are strings
            salespersons = ', '.join(str(person) for person in data.get('salespersons', []))
            sale_teams = ', '.join(str(team) for team in data.get('sale_teams', []))

            result.append({
                'product_name': data['product_name'],
                'category_name': data['category_name'],
                'salespersons': salespersons,
                'sale_teams': sale_teams,
                'periods': data['periods'],
            })

        return result
