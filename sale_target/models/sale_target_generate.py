import json

from dateutil.relativedelta import relativedelta

from odoo import models, fields, api, Command, _
from odoo.exceptions import ValidationError


class TargetGenerate(models.Model):
    _name = 'sale.target.generate'
    _description = 'Target Generate'
    _order = 'id'
    _inherit = ['mail.thread']

    company_id = fields.Many2one('res.company', string='Company', required=True, default=lambda self: self.env.company)
    currency_id = fields.Many2one('res.currency', related='company_id.currency_id', store=True)

    name = fields.Char("Name", required=True)

    date_from = fields.Date("From", required=True,
                            default=lambda self: fields.Date.today() + relativedelta(day=1, month=1), tracking=True)
    date_to = fields.Date("To", required=True, default=lambda self: fields.Date.today() + relativedelta(years=1, day=1,
                                                                                                        month=1) - relativedelta(
        days=1), tracking=True)
    periodicity = fields.Selection([('month', "Monthly"), ('quarter', "Quarterly"), ('year', "Yearly")], required=True,
                                   default='quarter', tracking=True)
    target_ids = fields.One2many('sales.target', 'target_id',
                                 readonly=True)
    state = fields.Selection([('draft', "Draft"), ('approved', "Approved"), ('done', "Done"), ('cancel', "Cancelled")],
                             required=True, default='draft', tracking=True)
    use_fiscal_year = fields.Boolean('Use Fiscal Year', default=False, tracking=True)

    @api.onchange('use_fiscal_year')
    def _onchange_use_fiscal_year(self):
        for plan in self:
            if plan.use_fiscal_year:
                # find fiscal year that covers today OR the plan's from/to
                fy = self.env['account.fiscal.year'].search([
                    ('date_from', '<=', plan.date_to or fields.Date.today()),
                    ('date_to', '>=', plan.date_from or fields.Date.today()),
                ], limit=1)

                if fy:
                    plan.date_from = fy.date_from
                    plan.date_to = fy.date_to

    @api.constrains('date_from', 'date_to')
    def _date_constraint(self):
        for plan in self:
            if not plan.date_to > plan.date_from:
                raise ValidationError(_("The start date must be before the end date."))

    def action_approve(self):
        self.state = 'approved'

    def action_draft(self):
        self.state = 'draft'

    def action_done(self):
        """Generate sales.target records when plan is set to done"""
        for plan in self:
            plan._generate_targets()
            plan.state = 'done'

    def action_cancel(self):
        self.state = 'cancel'

    @api.model
    def _date2name(self, dt, periodicity):
        if periodicity == 'month':
            return dt.strftime('%b %Y')
        elif periodicity == 'quarter':
            return f'{dt.year} Q{(dt.month // 3) + 1}'
        elif periodicity == 'year':
            return dt.strftime('%Y')
        return ''

    def _generate_targets(self):
        """Actually create the sales.target lines"""
        for plan in self:
            # clean old ones if re-run
            plan.target_ids.unlink()

            date_from = plan.date_from
            if plan.periodicity == 'month':
                timedelta = relativedelta(months=1, day=1)
                date_from = date_from - relativedelta(days=1) + timedelta
            elif plan.periodicity == 'quarter':
                timedelta = relativedelta(months=3, day=1)
                r_delta = relativedelta(month=(date_from.month // 3) * 3 + 1, day=1)
                if r_delta.month > 12:
                    d1 = r_delta.month - 12
                    r_delta = relativedelta(year=1, day=1) + relativedelta(month=d1, day=1)
                start_date = date_from + r_delta
                while start_date < date_from:
                    start_date += timedelta
                date_from = start_date
            else:  # yearly
                timedelta = relativedelta(years=1, month=1, day=1)
                date_from = date_from - relativedelta(days=1) + timedelta

            while date_from + timedelta - relativedelta(days=1) <= plan.date_to:
                self.env['sales.target'].create({
                    'name': self._date2name(date_from, plan.periodicity),
                    'from_date': date_from,
                    'to_date': date_from + timedelta - relativedelta(days=1),
                    'target_id': plan.id,  # link to generator
                })
                date_from += timedelta

    def action_open_target(self):
        self.ensure_one()
        return {
            "type": "ir.actions.act_window",
            "res_model": "sales.target",
            "name": _("Related targets"),
            "views": [[self.env.ref('sale_target.view_sales_target_tree').id, "list"]],
            "domain": [('target_id', '=', self.id)],
        }