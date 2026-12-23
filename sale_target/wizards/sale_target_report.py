# -*- coding: utf-8 -*-
from odoo import models, fields, api, _
from odoo.exceptions import UserError


class SalesTargetByReportWizard(models.TransientModel):
    _name = 'sale.target.report'
    _description = 'Sales Target Report Wizard'

    company_id = fields.Many2one('res.company', string='Company', default=lambda self: self.env.company, readonly=True)
    from_date = fields.Date(string='Start Date', required=True)
    to_date = fields.Date(string="End Date", required=True)
    product_ids = fields.Many2many('product.product', string="Products")
    sale_team_id = fields.Many2one('crm.team', string="Sales Team")
    salesperson_id = fields.Many2one('hr.employee', string='Salesperson')
    category_id = fields.Many2one('product.category', string="Category")

    def print_report(self):
        """Generate the Excel report."""
        # Fetch data
        data_fetch = self.env['sale.target.data.fetch']
        records = data_fetch.get_data(
            self.company_id, self.from_date, self.to_date,
            self.sale_team_id, self.salesperson_id, self.product_ids, self.category_id
        )

        if not records:
            raise UserError(_('No data found for the selected criteria.'))

        # Generate XLSX report
        return {
            'type': 'ir.actions.act_url',
            'url': f'/download/excel2?id={self.id}&model={self._name}&report_name=Sales Target Report',
            'target': 'new',
        }
