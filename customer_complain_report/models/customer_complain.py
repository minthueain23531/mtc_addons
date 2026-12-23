# -*- coding: utf-8 -*-
from odoo import fields,api,models


class CustomerComplain(models.TransientModel):

    _name = 'customer.complain'
    _description = "Customer Complain"

    company_id = fields.Many2one('res.company', 'Company',
                                 default=lambda self: self.env.user.company_id.id)
    date_from = fields.Date('date_from', required=True)
    date_to = fields.Date('date_to', required=True)

    def print_report(self):
        data = {
            'date_from': self.date_from.strftime('%Y-%m-%d') if self.date_from else '',
            'date_to': self.date_to.strftime('%Y-%m-%d') if self.date_to else '',
            'company_id': self.company_id.id if self.company_id else False,
        }
        return self.env.ref('customer_complain_report.customer_complain_pdf').report_action(self, data=data)

