from odoo import api, fields, models


class PickingType(models.Model):
    _inherit = "stock.picking.type"

    use_transportation_charges = fields.Boolean(string="Use Transportation Charges", default=False)
