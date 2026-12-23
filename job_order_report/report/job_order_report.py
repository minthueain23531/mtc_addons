# -*- coding: utf-8 -*-
from odoo import models, http, _
from odoo.http import request
from odoo.exceptions import UserError


class JobOrderReport(models.TransientModel):
    _name = "report.job_order_report.job_order_reports"
    _description = "Job Order Report"

    def _get_report_values(self, docids, data=None):
        date_from = data.get('date_from', False)
        date_to = data.get('date_to', False)
        company_id = data.get('company_id', False)

        condition_str = " "

        if company_id:
            condition_str += " and mrp.company_id = " + str(company_id)

        if date_from and date_to:
            condition_str += f" and TO_CHAR(mrp.date_start, 'YYYY-MM-DD') between '{date_from}' and '{date_to}'"

        self.env.cr.execute(f"""
            SELECT 
                mrp.name AS job_order_no,
                pt.name->>'en_US' AS product,
                mrp.product_qty AS qty,
                TO_CHAR(mrp.date_start, 'YYYY-MM-DD') AS start_date,
                TO_CHAR(mrp.date_finished, 'YYYY-MM-DD') AS end_date,
                CASE 
                    WHEN mrp.state = 'done' THEN 'Finished'
                    WHEN mrp.state IN ('confirmed', 'planned', 'progress') THEN 'Ongoing'
                    ELSE 'Other'
                END AS status
            FROM 
                mrp_production mrp
            INNER JOIN product_product AS pp ON pp.id = mrp.product_id
            INNER JOIN product_template AS pt ON pt.id = pp.product_tmpl_id
            WHERE mrp.state not in ('draft' ,'cancel')
            {condition_str}
            ORDER BY mrp.date_start
        """)

        records = self.env.cr.dictfetchall()

        if not records:
            raise UserError(_('There is no data.'))

        for idx, row in enumerate(records, start=1):
            row['sr_no'] = idx

        return {
            'docs': records,
            'company': self.env.company,
            'o': self.env.user,
            'date_from': date_from,
            'date_to': date_to,
            'company_id': company_id,
        }
