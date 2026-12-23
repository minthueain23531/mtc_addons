from odoo import models


class MaterialUsageLine(models.Model):
    _inherit = 'material.usage.line'

    def _prepare_move_values(self):
        vals = super()._prepare_move_values()
        if self.material_id.scheduled_date:
            vals['back_date'] = self.material_id.scheduled_date
        return vals
