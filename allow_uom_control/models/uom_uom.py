from odoo import models, fields


class Uom(models.Model):
    _inherit = "uom.uom"

    rounding = fields.Float(
        'Rounding Precision', default=0.00001, digits=0, required=True,
        help="The computed quantity will be a multiple of this value. "
             "Use 1.0 for a Unit of Measure that cannot be further split, such as a piece.")