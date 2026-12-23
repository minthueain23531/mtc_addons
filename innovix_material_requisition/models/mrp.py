from odoo import fields, models, api, _

"""
        This class is used to get multiple MR in manufacturing order.
        """


class ManufacturingOrder(models.Model):
    _inherit = "mrp.production"

    mr_ids = fields.Many2many(
        "material.requisition", string="MR ID", domain=[("register_to_mo", "=", True)]
    )


class MrpWorkOrder(models.Model):
    _inherit = "mrp.workorder"

    # for report py3o
    def get_bom_line_product_codes(self):
        self.ensure_one()
        matching_codes = []

        bom = self.production_id.bom_id
        current_workcenter = self.workcenter_id

        if not bom:
            return []

        for line in bom.bom_line_ids:
            if (
                line.operation_id
                and line.operation_id.workcenter_id == current_workcenter
            ):
                if line.product_id and line.product_id.default_code:
                    matching_codes.append(line.product_id.default_code)

        if len(matching_codes) > 1:
            return ", ".join(matching_codes)
        return matching_codes
