from odoo import models, fields, api, _
from odoo.exceptions import UserError
from datetime import datetime, timedelta
from dateutil.relativedelta import relativedelta
import calendar


class PlanSaleReportDataFetch(models.TransientModel):
    _name = 'plan.sale.report.data.fetch'
    _description = 'Plan Sale Report Data Fetch'

    def get_period_year_month(self, start_date, end_date):
        """ Get list of year and month pair """
        result = []
        current_date = start_date

        while current_date <= end_date:
            result.append((current_date.year, current_date.month))
            # Move to the next month
            if current_date.month == 12:
                current_date = datetime(current_date.year + 1, 1, 1)
            else:
                current_date = datetime(current_date.year, current_date.month + 1, 1)

        return result

    def get_months_between(self, date_from, date_to):
        months = []
        current = date_from.replace(day=1)
        end = date_to.replace(day=1)

        while current <= end:
            months.append(current.strftime('%b-%Y'))
            current += relativedelta(months=1)

        return months

    def get_data(self, *args):
        year_from_id, year_to_id, month_from_id, month_to_id, product_ids = args
        date_from = datetime(year_from_id.year, int(month_from_id), 1) + timedelta(hours=6.5)
        last_day = calendar.monthrange(year_to_id.year, int(month_to_id))[1]
        date_to = datetime(year_to_id.year, int(month_to_id), last_day) + timedelta(hours=6.5)
        period_list = self.get_period_year_month(date_from, date_to)
        month_list = self.get_months_between(date_from, date_to)
        result = [{
            'date_range': [date_from, date_to],
            'month': month_list,
            'line':[]
        }]
        for product in product_ids:
            result[0]['line'].append({
                'product': product.product_tmpl_id.name,
            })

            plans = self.env['plan.production'].search([('product_id', '=', product.id)])
            if plans:
                result[0]['line'][-1]['plans']= []
                for plan in plans:
                    plan_result = (plan.plan_pro_year_id.year, int(plan.production_month))
                    plan_date_from = datetime(plan.plan_pro_year_id.year, int(plan.production_month), 1) + timedelta(hours=6.5)
                    plan_last_day = calendar.monthrange(plan.plan_pro_year_id.year, int(plan.production_month))[1]
                    plan_date_to = datetime(plan.plan_pro_year_id.year, int(plan.production_month), plan_last_day) + timedelta(hours=6.5)

                    #sale order count associated with plan
                    sale_ids = self.env['sale.order'].search([('state', '=', 'sale'),('date_order', '>=', plan_date_from), ('date_order', '<=', plan_date_to)])
                    sale_count = sum(
                        1 for sale in sale_ids if sale.order_line.filtered(lambda l: l.product_id.id == product.id)
                    )

                    #manufacture order count associated with plan
                    mo_count = self.env['mrp.production'].search_count(
                        [('state', '=', 'done'), ('product_id', '=', product.id),
                         ('date_finished', '>=', plan_date_from), ('date_finished', '<=', plan_date_to)])

                    if plan_result in period_list:
                        result[0]['line'][-1]['plans'].append({
                            'plan_qty': plan.plan_qty,
                            'plan_month': dict(plan._fields['production_month'].selection).get(plan.production_month)[:3] + '-' + str(plan.plan_pro_year_id.year),
                            'sale_count': sale_count,
                            'mo_count': mo_count,
                        })

        return result
