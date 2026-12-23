from odoo import models, fields, api, _
from odoo.addons.custom_calculate_document_uom.calculate_ground_qty import calculate_ground_qty
from odoo.exceptions import ValidationError,UserError


class PurchaseRequisition(models.Model):
    _inherit = 'purchase.requisition'

    def action_confirm(self):
        self.ensure_one()

        if not self.line_ids:
            raise UserError(_(
                "You cannot confirm agreement '%(agreement)s' because "
                "it does not contain any product lines.",
                agreement=self.name
            ))

        if self.requisition_type == 'blanket_order':
            for line in self.line_ids:
                if not line.is_foc and line.price_unit <= 0.0:
                    raise UserError(_(
                        'You cannot confirm a blanket order with lines missing a price.'
                    ))

                if line.product_qty <= 0.0:
                    raise UserError(_(
                        'You cannot confirm a blanket order with lines missing a quantity.'
                    ))

                line._create_supplier_info()

        self.state = 'confirmed'

        return True


class PurchaseAgreement(models.Model):
    _inherit = "purchase.requisition.line"

    base_uom_name = fields.Char('Base UOM', compute='_compute_base_uom', store=True)
    base_qty = fields.Float('Base Qty', compute='_compute_base_qty', digits='Product Unit of Measure', default=1,
                            store=True)
    ground_qty = fields.Char('Inventory Qty', store=True, compute='_compute_ground_qty')
    is_foc = fields.Boolean(string='FOC', default=False)

    @api.constrains('is_foc','price_unit')
    def _check_price_unit(self):
        for rec in self :
            if not rec.is_foc and rec.price_unit == 0.0:
                raise ValidationError(_('Unit Price cannot be zero'))


    @api.onchange('is_foc', 'price_unit')
    def _onchange_unit_price(self):
        for line in self:
            if line.is_foc:
                line.price_unit = 0.0

    @api.depends('product_id', 'product_qty', 'product_uom_id')
    def _compute_ground_qty(self):
        for rec in self:
            rec.ground_qty = calculate_ground_qty(rec, rec.product_id, rec.product_qty, rec.product_uom_id)
            # allowed = rec.product_id.product_tmpl_id.allow_uom_ids
            # if not allowed:
            #     rec.ground_qty = 0
            #     continue
            # base_uom = allowed[0]
            # if rec.product_uom_id == base_uom:
            #     target_uom = rec.product_id.uom_id
            # else:
            #     target_uom = base_uom
            #
            # rec.ground_qty = rec.product_uom_id._compute_quantity(
            #     rec.product_qty,
            #     target_uom
            # )

    @api.depends('product_uom_id')
    def _compute_base_uom(self):
        for rec in self:
            rec.base_uom_name = rec.product_id.uom_id.display_name

    @api.depends('product_qty', 'product_uom_id')
    def _compute_base_qty(self):
        for rec in self:
            amount = rec.product_uom_id._compute_quantity(rec.product_qty, rec.product_id.uom_id, rounding_method='HALF-UP')
            rec.base_qty = amount

    previous_uom_id = fields.Many2one('uom.uom', string="Previous UOM", store=True)

    @api.model_create_multi
    def create(self, vals_list):
        records = super().create(vals_list)
        # Save initial UOM as base reference
        for rec in records:
            rec.previous_uom_id = rec.product_uom_id
        return records

    @api.onchange('product_uom_id')
    def _onchange_product_uom_id(self):
        for rec in self:
            base_uom = rec.previous_uom_id or rec.product_uom_id
            new_uom = rec.product_uom_id

            if not base_uom or not new_uom:
                continue

            try:
                rec.product_qty = base_uom._compute_quantity(rec.product_qty, new_uom, rounding_method='HALF-UP')
                rec.previous_uom_id = new_uom
            except:
                pass


