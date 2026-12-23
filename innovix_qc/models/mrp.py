from odoo import api, fields, models, _
from datetime import date, datetime


class MRP(models.Model):
    _inherit = 'mrp.production'

    need_quality_check = fields.Boolean()
    quality_check_todo = fields.Boolean(compute='_compute_check')

    def _compute_check(self):
        return super()._compute_check()

    def action_open_quality_control(self):

        return {
            "type": "ir.actions.act_window",
            "name": _("Print Control"),
            "res_model": "quality.print.control",
            "view_mode": "form",
            # "res_id": self.id,
            'context': {
                'default_product_id': self.product_id.id,
                'default_date': date.today(),
                'default_total_qty': self.product_qty,
                'default_received_date': self.date_finished,
                'default_ref_no': self.name,
                'default_product_ids': [(6, 0, self.product_id.ids)],
                'default_print_type': 'InBound',
            },
            "target": "new",
            "views": [
                (
                    self.env.ref(
                        "innovix_qc.quality_print_control_wizard_view"
                    ).id,
                    "form",
                )
            ],
        }
