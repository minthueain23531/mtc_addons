# -*- coding: utf-8 -*-
from odoo import models, http, _
from odoo.http import request
from odoo.exceptions import UserError


class CustomerComplainReport(models.TransientModel):
    _name = "report.customer_complain_report.customer_complain_reports"
    _description = "Customer Complain Reports"

    def _get_report_values(self, docids, data=None):
        date_from = data.get('date_from', False)
        date_to = data.get('date_to', False)
        company_id = data.get('company_id', False)

        condition_str = " "

        if company_id:
            condition_str += " and cc.company_id = " + str(company_id)

        if date_from and date_to:
            condition_str += f" AND TO_CHAR(cc.complain_date, 'YYYY-MM-DD') BETWEEN '{date_from}' AND '{date_to}'"
        elif date_from:
            condition_str += f" AND TO_CHAR(cc.complain_date, 'YYYY-MM-DD') = '{date_from}'"
        elif date_to:
            condition_str += f" AND TO_CHAR(cc.complain_date, 'YYYY-MM-DD') = '{date_to}'"

        self.env.cr.execute(f"""
            SELECT 
                cc.name AS complain_no,
                cc.number_of_complain AS no_of_complain,
                so.name AS job_order,
                TO_CHAR(cc.inspection_date, 'YYYY-MM-DD') as inspection_date,
                TO_CHAR(cc.delivery_date, 'YYYY-MM-DD') as delivery_date,
                TO_CHAR(cc.complain_date, 'YYYY-MM-DD') as complain_date,
                TO_CHAR(cc.target_date, 'YYYY-MM-DD') as target_date,
                TO_CHAR(cc.complete_date, 'YYYY-MM-DD') as complete_date,
                cc.description,
                rp.name AS customer,
                rc.name AS root_cause,
                cs.name AS solution,
                cms.name->>'en_US' as action,
                cc.remark
            FROM 
                customer_complaint cc
            LEFT JOIN sale_order so ON so.id = cc.sale_order_id
            LEFT JOIN root_cause rc ON rc.id = cc.root_cause_id
            LEFT JOIN complaint_solution cs ON cs.id = cc.solution_id
            LEFT JOIN complaint_stage cms ON cms.id = cc.complaint_stage_id
            LEFT JOIN res_partner rp ON rp.id = cc.partner_id
            WHERE 1=1
            {condition_str}
            ORDER BY cc.complete_date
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
