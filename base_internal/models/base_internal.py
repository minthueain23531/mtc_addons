from odoo import _, api, fields, models
from odoo.exceptions import ValidationError, UserError
import re
import base64
from PIL import Image
from io import BytesIO


class Partner(models.Model):
    _inherit = 'res.partner'

    code = fields.Char(string='Code')
    nrc_no_id = fields.Many2one('nrc.no', string="NRC No.", tracking=True)
    nrc_code_id = fields.Many2one('nrc.code', string='NRC Code', domain="[('nrc_no_id','=',nrc_no_id)]", tracking=True)
    nrc_type_id = fields.Many2one('nrc.type', string="NRC Type", tracking=True)
    nrc_desc = fields.Char('NRC Description', tracking=True)
    nrc_front_img = fields.Binary('Front', attachment=True)
    nrc_back_img = fields.Binary('Back', attachment=True)
    principal = fields.Char('Principal', tracking=True)
    contracts_term_and_condition = fields.Char('Contracts Terms and Conditions', tracking=True)
    factory_name = fields.Char('Factory Name', tracking=True)
    factory_address = fields.Char('Factory Address', tracking=True)
    shipment = fields.Char('Shipment', tracking=True)
    port_of_loading = fields.Char('Port of Loading', tracking=True)
    specific_property_product_pricelist = fields.Many2one('product.pricelist', string="Specific Property Pricelist",
                                                          tracking=True)
    legal_doc = fields.Binary('Legal Doc')
    legal_doc_filename = fields.Char('Legal Doc Filename')
    crc_bl = fields.Binary('CRC & BL')
    crc_bl_filename = fields.Char('CRC & BL Filename', tracking=True)
    legal_authorization_documents = fields.Binary('Legal Authorization Documents')
    legal_authorization_documents_filename = fields.Char('Legal Authorization Documents Filenames')
    supplier_financial_status = fields.Binary('Supplier Financial Status (SOFP, SOPL, etc)', tracking=True)
    team_id = fields.Many2one('crm.team', string="Sales Team", tracking=True)
    country_id = fields.Many2one(
        'res.country',
        string='Country',
        default=lambda self: self.env['res.country'].search([('code', '=', 'MM')], limit=1)
    )

    @api.constrains('nrc_front_img')
    def _check_nrc_front_img_size(self):
        for record in self:
            if record.nrc_front_img:
                data = base64.b64decode(record.nrc_front_img)
                img = Image.open(BytesIO(data))
                if img.width > 128 or img.height > 128:
                    raise ValidationError("NRC Front Image exceeds 128x128 px")

    # @api.model_create_multi
    # def create(self, vals_list):
    #     """Inherited method to format the name for multiple records."""
    #     for vals in vals_list:
    #         if 'name' in vals:
    #             vals['name'] = self.format_name(vals['name'])
    #     return super(Partner, self).create(vals_list)

    # def write(self, vals):
    #     """inherited method to format the name"""
    #     if 'name' in vals:
    #         vals['name'] = self.format_name(vals['name'])
    #     return super(Partner, self).write(vals)

    @api.onchange('name')
    def _onchange_name_check_duplicate(self):
        """Check for duplicate partner names and show warning message"""
        if self.name:
            # Search for existing partners with same name
            # Exclude current record if editing
            domain = [('name', '=ilike', self.name)]
            if self.id:
                domain.append(('id', '!=', self.id))

            existing_partner = self.env['res.partner'].search(domain, limit=1)

            if existing_partner:
                # Build partner type information
                partner_types = []
                if existing_partner.customer_rank > 0:
                    partner_types.append('Customer')
                if existing_partner.supplier_rank > 0:
                    partner_types.append('Vendor')

                type_info = '/'.join(partner_types) if partner_types else 'Partner'

                # Return warning message
                return {
                    'warning': {
                        'title': 'Duplicate Name Detected',
                        'message': (
                            f"A partner with the name '{self.name}' already exists in the system.\n\n"
                            f"Type: {type_info}\n"
                            f"Please verify if this is a duplicate before saving."
                        )
                    }
                }

    def format_name(self, name):
        """format the name of the partner"""
        if not name:
            return name
        return ' '.join(word.capitalize() for word in name.split())

    def name_get(self):
        res = []
        for partner in self:
            name = partner.name or ''
            if partner.code:
                name = f"[{partner.code}] {partner.name or ''}"
            res.append((partner.id, name))
        return res

    @api.model
    def name_search(self, name='', args=None, operator='ilike', limit=100):
        if args is None:
            args = []
        domain = args.copy()
        if name:
            domain = ['|', ('code', operator, name), ('name', operator, name)] + args
        partners = self.search(domain, limit=limit)
        return partners.name_get()

    def _compute_display_name(self):
        """Show both customer code (ref) and name in dropdowns and form views."""
        super()._compute_display_name()
        for partner in self:
            code = partner.code or ''
            name = partner.name or ''
            if code:
                partner.display_name = f"[{code}] {name}"
            else:
                partner.display_name = name

    # @api.constrains('customer_rank', 'supplier_rank', 'crc_bl')
    # def _check_crc_required_for_customer(self):
    #     for rec in self:
    #         if rec.customer_rank > 0 and not rec.crc_bl:
    #             raise ValidationError("CRC & BL is required for Customers.")

    # for report py3o
    def _get_child_partner_info(self):
        partner_name = ''
        if self.child_ids:
            for child_partner in self.child_ids:
                partner_name = child_partner.name or ''
                break
        return partner_name

    @api.constrains('email', 'phone', 'mobile')
    def _check_regex(self):
        # Regex patterns
        email_pattern = re.compile(r'^[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+$')
        phone_pattern = re.compile(r'^\+?[0-9\s\-\(\)]{7,20}$')  # Allows +,-,space,() and 7–15 digits

        for rec in self:
            # Validate email
            if rec.email and not email_pattern.match(rec.email):
                raise UserError(_("Invalid Email format: %s") % rec.email)

            # Validate phone
            if rec.phone and not phone_pattern.match(rec.phone):
                raise UserError(_("Invalid Phone format: %s. Use digits only, optional +, length 7–15") % rec.phone)

            # Validate mobile
            if rec.mobile and not phone_pattern.match(rec.mobile):
                raise UserError(
                    _("Invalid Mobile format: %s. Use digits only, optional +, length 7–15") % rec.mobile)
