from datetime import date

from odoo import models, fields, api, _


# This is created by HSN
class ResPartner(models.Model):
    _inherit = "res.partner"
    # These fields are created for vendor and purchase order view
    date = fields.Date(string='Date')
    business_license_from = fields.Date(string='Business License Period From')
    business_license_to = fields.Date(string='Business License Period To')
    partner_code = fields.Char(string='Vendor Code')
    nature_of_business = fields.Char(string='Nature of Business')
    registration_no = fields.Char(string='Registration No')
    tax_registration_code = fields.Char(string='Tax Registration Code')
    supplier_mill_name = fields.Char(string='Supplier (Mill) Name')
    fax = fields.Char(string='Fax')
    country_id = fields.Many2one('res.country', string='Country')
    supplier_type_id = fields.Many2one('supplier.type', string='Partner Type')
    # product_ids = fields.Many2many('product.template', string='Main Sales Products')
    is_coa_installed = fields.Boolean(default=True)
    vendor_product_ids = fields.Many2many(
        'product.product',
        string="Ordered Products",
        compute="_compute_vendor_product_ids",
        store=False
    )
    new_industry_id = fields.Many2many('res.partner.industry', string='Industry')
    is_customer = fields.Boolean(string='Is Customer')
    is_vendor = fields.Boolean(string='Is Vendor')
    is_license_expired = fields.Boolean(string="Is License Expired",compute="_compute_license_status",store=False)

    #Display rows in red whose business license has expired in the list view.
    @api.depends('business_license_to')
    def _compute_license_status(self):
        today = date.today()
        for partner in self:
            if partner.business_license_to and partner.business_license_to < today:
                partner.is_license_expired = True
            else:
                partner.is_license_expired = False

    @api.onchange('is_customer', 'is_vendor')
    def _onchange_is_customer_vendor(self):
        for rec in self:
            # Update ranks
            rec.customer_rank = 1 if rec.is_customer else 0
            rec.supplier_rank = 1 if rec.is_vendor else 0

            # Only show alert if _origin exists (record is not brand new)
            if rec._origin and rec._origin.id:
                if rec.is_customer != rec._origin.is_customer:
                    return {
                        'warning': {
                            'title': "Customer Alert",
                            'message': "You have checked or unchecked 'Is Customer'."
                        }
                    }

                if rec.is_vendor != rec._origin.is_vendor:
                    return {
                        'warning': {
                            'title': "Vendor Alert",
                            'message': "You have checked or unchecked 'Is Vendor'."
                        }
                    }



    @api.onchange('customer_rank')
    def _onchange_set_customer(self):
        for rec in self:
            if rec.customer_rank:
                rec.is_customer = True


    def _compute_vendor_product_ids(self):
        for partner in self:
            if partner.id:
                products = self.env['purchase.order.line'].search([
                    ('partner_id', '=', partner.id)
                ]).mapped('product_id')
                partner.vendor_product_ids = products
            else:
                partner.vendor_product_ids = False


class ResPartnerIndustry(models.Model):
    _inherit = "res.partner.industry"
