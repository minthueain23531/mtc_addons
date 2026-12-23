from odoo import models, fields, api, _
from odoo.exceptions import ValidationError



class ResPartnerType(models.Model):
    _name = "res.partner.type"
    _rec_name = 'type'
    _description = "Partner Type"

    type = fields.Char(string='Type')
    type_code = fields.Char(string='Type Code', required=True)
    partner_type = fields.Selection([('customer', 'Customer'),
                                     ('supplier', 'Supplier')], string='Partner Type', default='customer')

    @api.constrains('type', 'partner_type')
    def _check_unique_type(self):
        for record in self:
            if record.type and self.search_count([
                ('type', '=', record.type),
                ('partner_type', '=', record.partner_type),
                ('id', '!=', record.id)
            ]) > 0:
                raise ValidationError("Type must be unique per Partner Type!")

    @api.constrains('type_code')
    def _check_unique_type_code(self):
        for record in self:
            if record.type_code and self.search_count([
                ('type_code', '=', record.type_code),
                ('id', '!=', record.id)
            ]) > 0:
                raise ValidationError("Type Code must be unique!")