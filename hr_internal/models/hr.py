from odoo import models, fields

class HrDepartmentInherit(models.Model):
    _inherit = 'hr.department'

    analytic_distribution = fields.Json(
        inverse="_inverse_analytic_distribution",
    )
    analytic_precision = fields.Integer(default=2)

    def _inverse_analytic_distribution(self):
        pass
