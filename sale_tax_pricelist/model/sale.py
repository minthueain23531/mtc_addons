# -*- coding: utf-8 -*-

from odoo import api, fields, models, _
from odoo.exceptions import ValidationError


class SaleOrder(models.Model):
    _inherit = "sale.order"

    tax_type = fields.Selection([('non', 'Type B'), ('tax', 'Type A')], required=True, string="Voucher Type", default='tax')
    pricelist_id = fields.Many2one(
        comodel_name='product.pricelist',
        string="Pricelist",
        compute='_compute_pricelist_id',
        store=True, readonly=False, precompute=True, check_company=True,  # Unrequired company
        tracking=1,
        domain="['|', ('company_id', '=', False), ('company_id', '=', company_id), ('tax_type', '=', tax_type)]",
        help="If you change the pricelist, only newly added lines will be affected.")

    def _compute_pricelist_id(self):
        return super(SaleOrder, self)._compute_pricelist_id()

    @api.constrains('tax_type')
    def constrains_tax_type(self):
        if self.state != 'draft':
            raise ValidationError('Can not change tax type on invalid state.')
        self.order_line._compute_tax_id()

    def _prepare_invoice(self):
        """Prepare the dict of values to create the new invoice for a purchase order."""
        res = super(SaleOrder, self)._prepare_invoice()
        self.ensure_one()
        res.update({'tax_type': self.tax_type})
        return res


class SaleOrderLine(models.Model):
    _inherit = "sale.order.line"

    @api.depends('product_id', 'company_id', 'order_id.tax_type')
    def _compute_tax_id(self):
        res = super()._compute_tax_id()
        for rec in self:
            if rec.order_id:
                if rec.order_id.tax_type == 'tax':
                    return res
                else:
                    rec.tax_id = False

