from odoo import models, fields, api


class GenerateUOM(models.TransientModel):
    _name = "generate.uom"
    _description = "Generate Uom"

    allow_uom_id = fields.Many2one('allow.uom', string="Name")
    display_name = fields.Char(string="Display Name")
    uom_id = fields.Many2one('uom.uom', string="UOM")
    name = fields.Char(string="Name", default='NOS')
    conversion_rate = fields.Float(string="Ratio")
    # rounding = fields.Float(
    #     'Rounding Precision', default=0.00010, digits=0)
    uom_type = fields.Selection([
        ('bigger', 'Bigger than the reference Unit of Measure'),
        ('reference', 'Reference Unit of Measure for this category'),
        ('smaller', 'Smaller than the reference Unit of Measure')], 'Type',
        default='smaller')
    product_tmpl_id = fields.Many2one('product.template', string="Product Template")
    is_ton_to_nos = fields.Boolean(compute='compute_ton_to_nos',default=True)
    conversion_rate_readonly = fields.Boolean(
        compute='_compute_conversion_rate_readonly'
    )
    rounding = fields.Float('Rounding Precision', default=1, digits='Product Unit of Measure' )

    @api.depends('is_ton_to_nos')
    def _compute_conversion_rate_readonly(self):
        for rec in self:
            rec.conversion_rate_readonly = rec.is_ton_to_nos

    @api.depends('product_tmpl_id', 'product_tmpl_id.categ_id', 'product_tmpl_id.categ_id.formula_type')
    def compute_ton_to_nos(self):
        for rec in self:
            formula = rec.product_tmpl_id.categ_id.calculation_required
            rec.is_ton_to_nos = formula


    # @api.onchange('allow_uom_id')
    # def _onchange_allow_uom_id(self):
    #     if self.allow_uom_id:
    #         self.display_name = self.allow_uom_id.name

    def action_create(self):
        uom_category_id = self.uom_id.category_id.id
        uom_ids = self.env['uom.category'].browse(uom_category_id).uom_ids
        existing_uom = uom_ids.filtered(lambda uom: uom.display_name == self.name and uom.ratio == self.conversion_rate and
                                        uom.uom_type == self.uom_type)
        uom_type = self.product_tmpl_id.categ_id.default_uom_category_id.uom_type or None
        if not existing_uom:
            new_uom = self.env['uom.uom'].create({
                'name': self.name,
                'ratio': self.conversion_rate,
                'display_name': self.name,
                'category_id': uom_category_id,
                'uom_type': uom_type,
                'formula_type': 'ton_to_nos',
                'rounding': self.rounding,
            })
            self.product_tmpl_id.allow_uom_ids += new_uom
        else:
            self.product_tmpl_id.allow_uom_ids += existing_uom[0]
        return True
