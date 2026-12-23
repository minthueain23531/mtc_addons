from odoo import api, fields, models, _
from datetime import date, datetime, timedelta

class ResBranch(models.Model):
    _name = "res.branch"
    _description = "Res Branch"

    @api.model
    def _default_company(self):
        return self.env.company

    name = fields.Char(string="Branch", copy=False)
    company_id = fields.Many2one(
        comodel_name="res.company",
        string="Company",
        index=True,
        default=_default_company,
    )
    analytic_distribution = fields.Json(
        inverse="_inverse_analytic_distribution",
    )
    analytic_precision = fields.Integer(default=2)

    def _inverse_analytic_distribution(self):
        pass