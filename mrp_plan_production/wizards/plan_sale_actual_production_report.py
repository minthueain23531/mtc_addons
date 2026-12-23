from odoo import models, fields, api, _
from odoo.exceptions import UserError


class PlanSaleActualProductionWizard(models.TransientModel):
    _name = 'plan.sale.actual.production.report'
    _description = 'Plan Sale and Actual Production Report Wizard'


    year_from_id = fields.Many2one('plan.production.year', string='Year From')
    year_to_id = fields.Many2one('plan.production.year', string='Year To')
    month_from = fields.Selection([
        ('1', 'January'),
        ('2', 'February'),
        ('3', 'March'),
        ('4', 'April'),
        ('5', 'May'),
        ('6', 'June'),
        ('7', 'July'),
        ('8', 'August'),
        ('9', 'September'),
        ('10', 'October'),
        ('11', 'November'),
        ('12', 'December')
    ], string="Month From")
    month_to = fields.Selection([
        ('1', 'January'),
        ('2', 'February'),
        ('3', 'March'),
        ('4', 'April'),
        ('5', 'May'),
        ('6', 'June'),
        ('7', 'July'),
        ('8', 'August'),
        ('9', 'September'),
        ('10', 'October'),
        ('11', 'November'),
        ('12', 'December')
    ], string="Month To")
    product_ids = fields.Many2many('product.product', string="Products")

    def print_report(self):
        """Generate the Excel report."""
        # Fetch data
        data_fetch = self.env['plan.sale.report.data.fetch']

        records = data_fetch.get_data(
            self.year_from_id, self.year_to_id, self.month_from, self.month_to,self.product_ids
        )

        if not records:
            raise UserError(_('No data found for the selected criteria.'))

        # Generate XLSX report
        return {
            'type': 'ir.actions.act_url',
            'url': f'/download/excel?id={self.id}&model={self._name}&report_name=Plan Sale and Actual Production Report',
            'target': 'new',
        }