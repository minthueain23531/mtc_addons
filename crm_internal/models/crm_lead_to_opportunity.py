from odoo import _, api, fields, models


class Lead2OpportunityPartner(models.TransientModel):
    _inherit = 'crm.lead2opportunity.partner'

    partner_name = fields.Char(
        'Company Name')
    tag_ids = fields.Many2many(
        'crm.tag', string='Tags')

    @api.model
    def default_get(self, fields_list):
        # OVERRIDE
        res = super().default_get(fields_list)
        if self._context.get('active_model') == 'crm.lead':
            lead_id = self.env['crm.lead'].browse(self._context.get('active_ids', []))
            if lead_id:
                res['partner_name'] = lead_id.partner_name
                if lead_id.tag_ids:
                    res['tag_ids'] = [(6, 0, lead_id.tag_ids.ids)]
        return res

    def _convert_handle_partner(self, lead, action, partner_id):
        context = dict(self.env.context, default_user_id=self.user_id.id)
        if action == 'create':
            context['default_is_customer'] = True
        lead.with_context(context)._handle_partner_assignment(
            force_partner_id=partner_id,
            create_missing=(action == 'create')
        )
