from odoo import models, fields, api, _


class ResPartner(models.Model):
    _inherit = "res.partner"


    def _partner_type_id_domain(self):
        if self.supplier_rank > 0:
            return [('partner_type', '=', 'supplier')]
        # elif self.customer_rank > 0:
        else:
            return [('partner_type', '=', 'customer')]

    partner_type_id = fields.Many2one('res.partner.type', string='Partner Type',domain=_partner_type_id_domain)

    # @api.model
    # def create(self, val):
    #     if 'partner_type_id' in val:
    #         partner_type = self.env['res.partner.type'].browse(val['partner_type_id'])
    #         val['code'] = self.get_partner_code_sequence(partner_type.type, partner_type.type_code)
    #     return super(ResPartner, self).create(val)

    # def get_partner_code_sequence(self, type, type_code):
    #     ir_sequence = self.env['ir.sequence']
    #     sequence_code = f"partner_code_seq_{type}_{type_code}"
    #
    #     # Find or create partner code sequence for this type and type code
    #     sequence = ir_sequence.search([('code', '=', sequence_code)], limit=1)
    #
    #     if not sequence:
    #         sequence = ir_sequence.create({
    #             'name': f"Partner Sequence for {type} - {type_code}",
    #             'code': sequence_code,
    #             'prefix': f"{type_code}",
    #             'padding': 7,
    #             'number_next': 1,
    #             'number_increment': 1,
    #         })
    #         return sequence.next_by_id()
    #
    #     return ir_sequence.next_by_code(sequence_code)