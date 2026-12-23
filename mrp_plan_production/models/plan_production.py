from odoo import models, fields, api, _


class PlanProduction(models.Model):
    _name = 'plan.production'
    _description = 'Plan Production'

    product_id = fields.Many2one('product.product', required=True,string='Product')
    # from_date = fields.Date(string='From Date', required=True)
    # to_date = fields.Date(string='To Date', required=True)
    plan_pro_year_id = fields.Many2one('plan.production.year',string='Year', required=True)
    production_month = fields.Selection([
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
    ], string="Month", tracking=True)
    plan_qty = fields.Integer(string='Plan Qty', required=True)

    @api.depends('product_id', 'plan_pro_year_id', 'production_month')
    def _compute_display_name(self):
        for rec in self:
            product = rec.product_id.product_tmpl_id.name if rec.product_id else None
            year = rec.plan_pro_year_id.year if rec.plan_pro_year_id else None
            month = dict(self._fields['production_month'].selection).get(rec.production_month) if rec.production_month else None
            # from_date = rec.from_date.strftime('%Y-%m-%d') if rec.from_date else None
            # to_date = rec.to_date.strftime('%Y-%m-%d') if rec.to_date else None
            name = product + '(' + month + ' / ' + str(year) + ')' if month and year else product
            rec.display_name = name