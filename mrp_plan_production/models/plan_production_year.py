from odoo import models, fields, api, _


class PlanProductionYear(models.Model):
    _name = 'plan.production.year'
    _description = 'Plan Production Year'
    _rec_name = 'year'

    year = fields.Integer(string='Year', required=True)