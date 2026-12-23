# Copyright 2015 ABF OSIELL <https://osiell.com>
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).
from odoo import _, api, fields, models
from odoo.exceptions import UserError


class AuditlogLog(models.Model):
    _name = "auditlog.log"
    _description = "Auditlog - Log"
    _order = "create_date desc"

    name = fields.Char("Resource Name", size=64)
    model_id = fields.Many2one(
        "ir.model", string="Model", index=True, ondelete="set null"
    )
    model_name = fields.Char(readonly=True)
    model_model = fields.Char(string="Technical Model Name", readonly=True)
    res_id = fields.Integer("Resource ID")
    user_id = fields.Many2one("res.users", string="User")
    method = fields.Char(size=64)
    line_ids = fields.One2many("auditlog.log.line", "log_id", string="Fields updated")
    http_session_id = fields.Many2one(
        "auditlog.http.session", string="Session", index=True
    )
    http_request_id = fields.Many2one(
        "auditlog.http.request", string="HTTP Request", index=True
    )
    log_type = fields.Selection(
        [("full", "Full log"), ("fast", "Fast log")], string="Type"
    )

    @api.model_create_multi
    def create(self, vals_list):
        """Insert model_name and model_model field values upon creation."""
        for vals in vals_list:
            if not vals.get("model_id"):
                raise UserError(_("No model defined to create log."))
            model = self.env["ir.model"].sudo().browse(vals["model_id"])
            vals.update({"model_name": model.name, "model_model": model.model})
        return super().create(vals_list)

    def write(self, vals):
        """Update model_name and model_model field values to reflect model_id
        changes."""
        if "model_id" in vals:
            if not vals["model_id"]:
                raise UserError(_("The field 'model_id' cannot be empty."))
            model = self.env["ir.model"].sudo().browse(vals["model_id"])
            vals.update({"model_name": model.name, "model_model": model.model})
        return super().write(vals)

    def action_open_audit_log_view(self, model, res_id):
        ir_model_id = self.env['ir.model'].search([('model', '=', model)], limit=1).id

        return {
            'name': 'Audit Log List',
            'type': 'ir.actions.act_window',
            'res_model': 'auditlog.log',
            'view_mode': 'list,form',
            'views': [[False, 'list'], [False, 'form']],
            'target': 'current',
            'domain': [
                ('model_id', '=', ir_model_id),
                ('res_id', '=', res_id)
            ],
            'context': {},
        }

    # def action_open_audit_log_view(self, model, res_id):
    #     main_model_id = self.env['ir.model'].search([('model', '=', model)], limit=1)
    #     domain = [
    #         ('model_id', '=', main_model_id.id),
    #         ('res_id', '=', res_id)
    #     ]
    #     main_record = self.env[model].browse(res_id)
    #
    #     # Find all one2many fields and add conditions for each child model
    #     for field_name, field in main_record._fields.items():
    #         if field.type == 'one2many':
    #             child_model_name = field.comodel_name
    #             child_records = main_record[field_name]
    #
    #             if not child_records:
    #                 continue
    #
    #             child_model_id = self.env['ir.model'].search([('model', '=', child_model_name)], limit=1)
    #
    #             if child_model_id:
    #                 domain.insert(0, '|')
    #                 domain.append(('model_id', '=', child_model_id.id))
    #                 domain.append(('res_id', 'in', child_records.ids))
    #
    #     print(">>>>>>>>>>>>>>>>>>>>>>>>>>>>>", domain)
    #     return {
    #         'name': 'Audit Log List',
    #         'type': 'ir.actions.act_window',
    #         'res_model': 'auditlog.log',
    #         'view_mode': 'list,form',
    #         'views': [[False, 'list'], [False, 'form']],
    #         'target': 'new',
    #         'domain': domain,
    #         'context': {},
    #     }


class AuditlogLogLine(models.Model):
    _name = "auditlog.log.line"
    _description = "Auditlog - Log details (fields updated)"

    field_id = fields.Many2one(
        "ir.model.fields", ondelete="set null", string="Field", index=True
    )
    log_id = fields.Many2one(
        "auditlog.log", string="Log", ondelete="cascade", index=True
    )
    old_value = fields.Text()
    new_value = fields.Text()
    old_value_text = fields.Text("Old value Text")
    new_value_text = fields.Text("New value Text")
    field_name = fields.Char("Technical name", readonly=True)
    field_description = fields.Char("Description", readonly=True)

    @api.model_create_multi
    def create(self, vals_list):
        """Ensure field_id is not empty on creation and store field_name and
        field_description."""
        for vals in vals_list:
            if not vals.get("field_id"):
                raise UserError(_("No field defined to create line."))
            field = self.env["ir.model.fields"].sudo().browse(vals["field_id"])
            vals.update(
                {"field_name": field.name, "field_description": field.field_description}
            )
        return super().create(vals_list)

    def write(self, vals):
        """Ensure field_id is set during write and update field_name and
        field_description values."""
        if "field_id" in vals:
            if not vals["field_id"]:
                raise UserError(_("The field 'field_id' cannot be empty."))
            field = self.env["ir.model.fields"].sudo().browse(vals["field_id"])
            vals.update(
                {"field_name": field.name, "field_description": field.field_description}
            )
        return super().write(vals)
