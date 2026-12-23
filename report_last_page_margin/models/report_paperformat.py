from odoo import _, api, fields, models
from odoo.exceptions import ValidationError


class ReportPaperformat(models.Model):
    _inherit = "report.paperformat"

    last_page_bottom_margin_only = fields.Boolean(
        string="Apply Bottom Margin Only on Last Page",
        help="Use Bottom Margin on the last PDF page and Other Pages Bottom Margin on the preceding pages.",
    )
    other_pages_bottom_margin = fields.Float(
        string="Other Pages Bottom Margin (mm)",
        default=10,
    )

    @api.constrains("last_page_bottom_margin_only", "margin_bottom", "other_pages_bottom_margin")
    def _check_last_page_margins(self):
        for paperformat in self.filtered("last_page_bottom_margin_only"):
            if not 0 <= paperformat.other_pages_bottom_margin <= paperformat.margin_bottom:
                raise ValidationError(_(
                    "Other Pages Bottom Margin must be between zero and the configured Bottom Margin."
                ))
