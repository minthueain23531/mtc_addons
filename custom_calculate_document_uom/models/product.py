from odoo import api, fields, models
from odoo.addons.custom_calculate_document_uom.calculator import get_amount
from odoo.exceptions import ValidationError, UserError


class ProductTemplate(models.Model):
    _inherit = 'product.template'

    formula_type = fields.Selection([('type_1', '(Thickness_mm × Width_mm × Length_mm× Density_mm) / 1000'), ('type_2', 'Length × M per Kg (Net Weight) (Density) / 1000'), ('ton_to_nos', 'Ton To Nos')], string="Formula", related='categ_id.formula_type')
    thick_uom_id = fields.Many2one('custom.uom', string="UOM")
    width_uom_id = fields.Many2one('custom.uom', string="UOM")
    length_uom_id = fields.Many2one('custom.uom', string="UOM")
    density_uom_id = fields.Many2one('custom.uom', string="UOM")
    qty_default_uom_id = fields.Many2one('custom.uom', string="Quantity UOM")
    allow_uom_ids = fields.Many2many('uom.uom', 'product_uom_rel', 'product_id', 'uom_id', string="Allow UOM (s)")
    total_tan_qty = fields.Float('Total Ton Qty', compute='_compute_total_tan_qty', store=True, digits='Product Unit of Measure')

    @api.constrains('allow_uom_ids')
    def _check_allow_uom_limit(self):
        for rec in self:
            if len(rec.allow_uom_ids) > 2 and rec.formula_type and rec.type != 'service':
                raise ValidationError("You can select a maximum of 2 UoMs only.")


    @api.depends('thick', 'width', 'length', 'density')
    def _compute_total_tan_qty(self):
        for rec in self:
            if rec.formula_type in ['type_1', 'type_2']:
                rec.total_tan_qty = get_amount(rec, {'thickness': rec.thick, 'width': rec.width,
                                          'length': rec.length, 'density': rec.density,
                                          'qty': 1, 'ton_qty': 1},
                                    type=rec.formula_type, take_back=False)
            else:
                rec.total_tan_qty = 0.0