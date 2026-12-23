from odoo import models

class IrActionsReport(models.Model):
    _inherit = "ir.actions.report"

    def _get_rendering_context(self, report, docids, data):
        context = super()._get_rendering_context(report, docids, data)
        # add report_name so it is available in templates
        context['report_name'] = report.report_name
        context['report_display_name'] = report.name  # UI-friendly name
        return context
