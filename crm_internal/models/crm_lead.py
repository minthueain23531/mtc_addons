from odoo import _, api, fields, models
from datetime import date,datetime
from odoo.exceptions import ValidationError, UserError
import re


class CrmLead(models.Model):
    _inherit = 'crm.lead'

    is_won_stage = fields.Boolean(
        compute="_compute_is_won_stage"
    )

    @api.depends("stage_id")
    def _compute_is_won_stage(self):
        won_stage = self.env['crm.stage'].search(
            [('is_won', '=', True)],
            limit=1
        )
        for record in self:
            record.is_won_stage = bool(
                record.stage_id
                and won_stage
                and record.stage_id.sequence >= won_stage.sequence
            )

    def action_sale_quotations_new(self):
        res = super().action_sale_quotations_new()

        quotation_stage = self.env['crm.stage'].search([
            ('is_quotation_stage', '=', True),
        ], limit=1)

        if quotation_stage:
            self.write({
                'stage_id': quotation_stage.id,
            })

        return res

    @api.constrains('email_from', 'email_cc', 'phone', 'mobile')
    def _check_regex(self):
        # Regex patterns
        email_pattern = re.compile(r'^[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+$')
        phone_pattern = re.compile(r'^\+?[0-9\s\-\(\)]{7,20}$')  # Allows +,-,space,() and 7–15 digits

        for rec in self:
            # Validate email
            if rec.email_from and not email_pattern.match(rec.email_from):
                raise UserError(_("Invalid Email format: %s") % rec.email_from)

            # Validate email_cc (can have multiple addresses separated by commas/semicolon)
            if rec.email_cc:
                emails = re.split(r'[;, ]+', rec.email_cc)
                for em in emails:
                    if em and not email_pattern.match(em):
                        raise UserError(_("Invalid CC Email format: %s") % em)

            # Validate phone
            if rec.phone and not phone_pattern.match(rec.phone):
                raise UserError(_("Invalid Phone format: %s. Use digits only, optional +, length 7–15") % rec.phone)

            # Validate mobile
            if rec.mobile and not phone_pattern.match(rec.mobile):
                raise UserError(
                    _("Invalid Mobile format: %s. Use digits only, optional +, length 7–15") % rec.mobile)

