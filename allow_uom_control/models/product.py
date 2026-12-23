from odoo import models, fields, api, _


class ProductTemplate(models.Model):
    _inherit = "product.template"

    product_uom_category_id = fields.Many2one(related='uom_id.category_id')
    allow_uom_ids = fields.Many2many('uom.uom', 'product_uom_rel', 'product_id', 'uom_id', string="Allow UOM (s)",
                                    )
    sale_uom_id = fields.Many2one('uom.uom', string='Sale UOM', domain="[('id', 'in', allow_uom_ids)]")
    allow_uom_names = fields.Char(
        string="Allow UOM Names",
        compute="_compute_allow_uom_info"
    )
    allow_uom_ratios = fields.Char(
        string="Allow UOM Ratios",
        compute="_compute_allow_uom_info"
    )
    has_default_uom = fields.Boolean(
        string="Has Default UOM",
        compute="_compute_has_default_uom_info",
        store=True,
    )

    @api.depends('categ_id.default_uom_category_id')
    def _compute_has_default_uom_info(self):
        for rec in self:
            rec.has_default_uom = bool(rec.categ_id.default_uom_category_id)


    @api.depends('allow_uom_ids')
    def _compute_allow_uom_info(self):
        for rec in self:
            names = []
            ratios = []
            for uom in rec.allow_uom_ids:
                if uom.uom_type != 'reference':
                    names.append(uom.display_name)
                    ratios.append(str(uom.ratio))

            if names and ratios:
                rec.allow_uom_names = ", ".join(names)
                rec.allow_uom_ratios = ", ".join(ratios)
            else:
                rec.allow_uom_names = False
                rec.allow_uom_ratios = False

    def action_add_uom(self):
        return {
            "type": "ir.actions.act_window",
            "name": _("Initialize UOM"),
            "res_model": "generate.uom",
            "view_mode": "form",
            "target": "new",
            "views": [
                (
                    self.env.ref(
                        "allow_uom_control.generate_uom_view_wizard"
                    ).id,
                    "form",
                )
            ],
            "context": {'default_uom_id': self.uom_id.id, 'default_product_tmpl_id': self.id,
                        'default_name': self.categ_id.custom_uom.name,
                        'default_conversion_rate': self.total_tan_qty,}
        }

    @api.onchange('categ_id')
    def set_uom_id_when_onchange_categ_id(self):
        if self.categ_id and self.categ_id.default_uom_category_id:
            ref_uom_id = self.categ_id.default_uom_category_id.uom_ids.filtered(lambda x: x.uom_type == 'reference')
            if ref_uom_id:
                self.uom_id = ref_uom_id[0].id
                self.uom_po_id = ref_uom_id[0].id

    @api.onchange('uom_id')
    def set_primary_allow_uom(self):
        if self.uom_id:
            if self.allow_uom_ids:
                to_remove = self.allow_uom_ids.filtered(lambda x: x.category_id != self.uom_id.category_id)
                if to_remove:
                    self.allow_uom_ids -= to_remove
                # self.allow_uom_ids -= self.allow_uom_ids[0]
                # self.allow_uom_ids = [(6, 0, self.allow_uom_ids.ids + self.uom_id.ids)]
                self.allow_uom_ids += self.uom_id
            else:
                self.allow_uom_ids = [(6, 0, [self.uom_id.id])]


class ProductCategory(models.Model):
    _inherit = "product.category"

    default_uom_category_id = fields.Many2one('uom.category', string="Default UOM Category")
