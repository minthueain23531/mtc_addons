from odoo import models, fields, api


class SupplierType(models.Model):
    _name = "supplier.type"
    _description = "Supplier Type"

    name = fields.Char('Name', required=True)


class ResPartner(models.Model):
    _inherit = "res.partner"

    is_coa_installed = fields.Boolean(default=True)
