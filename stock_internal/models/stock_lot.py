from odoo import api, fields, models, _
from odoo.exceptions import ValidationError


class StockLot(models.Model):
    _inherit = "stock.lot"

    name = fields.Char(
        string="Lot/Serial Number",
        default=lambda self: _("New"),
        required=True,
        index="trigram",
    )
    total_meter = fields.Float(string='Total Meter', digits='Product Unit of Measure', default=0.0)
    meter_pr_mt = fields.Float(string='Meter/MT', digits='Product Unit of Measure', default=0.0)
    total_ft = fields.Float(string='Total Ft', digits='Product Unit of Measure', default=0.0)
    ft_per_mt = fields.Float(string='Ft/MT', digits='Product Unit of Measure', default=0.0)
    product_qty = fields.Float('On Hand Quantity', compute='_product_qty', search='_search_product_qty',digits="Product Unit of Measure")

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if not vals.get("name") or vals["name"] == _("New"):
                vals["name"] = self.env["ir.sequence"].next_by_code(
                    "stock.lot.serial"
                )
        return super().create(vals_list)

    @api.constrains('name')
    #This method override odoo default
    def _check_unique_lot(self):
        for rec in self:
            if rec.name:
                duplicate = self.search([
                    ('name', '=', rec.name),
                    ('id', '!=', rec.id),
                ], limit=1)
                print("duplicate::::::",duplicate)
                if duplicate:
                    raise ValidationError(
                        _('Lot/Serial Number "%s" already exists!') % rec.name
                    )