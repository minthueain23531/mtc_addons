# Copyright 2016 ACSONE SA/NV
# License LGPL-3.0 or later (http://www.gnu.org/licenses/lgpl).
from odoo import _, api, exceptions, fields, models

from odoo.addons.bus.models.bus import channel_with_db, json_dump
from odoo.addons.web.controllers.utils import clean_action

DEFAULT_MESSAGE = "Default message"

SUCCESS = "success"
DANGER = "danger"
WARNING = "warning"
INFO = "info"
DEFAULT = "default"


class ResUsers(models.Model):
    _inherit = "res.users"

    @api.depends("create_date")
    def _compute_channel_names(self):
        for record in self:
            record.notify_success_channel_name = json_dump(
                channel_with_db(self.env.cr.dbname, record.partner_id)
            )
            record.notify_danger_channel_name = json_dump(
                channel_with_db(self.env.cr.dbname, record.partner_id)
            )
            record.notify_warning_channel_name = json_dump(
                channel_with_db(self.env.cr.dbname, record.partner_id)
            )
            record.notify_info_channel_name = json_dump(
                channel_with_db(self.env.cr.dbname, record.partner_id)
            )
            record.notify_default_channel_name = json_dump(
                channel_with_db(self.env.cr.dbname, record.partner_id)
            )

    notify_success_channel_name = fields.Char(compute="_compute_channel_names")
    notify_danger_channel_name = fields.Char(compute="_compute_channel_names")
    notify_warning_channel_name = fields.Char(compute="_compute_channel_names")
    notify_info_channel_name = fields.Char(compute="_compute_channel_names")
    notify_default_channel_name = fields.Char(compute="_compute_channel_names")

    def notify_success(
        self,
        message="Default message",
        title=None,
        sticky=False,
        target=None,
        action=None,
        params=None,
    ):
        title = title or _("Success")
        self._notify_channel(SUCCESS, message, title, sticky, target, action, params)

    def notify_danger(
        self,
        message="Default message",
        title=None,
        sticky=False,
        target=None,
        action=None,
        params=None,
    ):
        title = title or _("Danger")
        self._notify_channel(DANGER, message, title, sticky, target, action, params)

    def notify_warning(
        self,
        message="Default message",
        title=None,
        sticky=False,
        target=None,
        action=None,
        params=None,
    ):
        title = title or _("Warning")
        self._notify_channel(WARNING, message, title, sticky, target, action, params)

    def notify_info(
        self,
        message="Default message",
        title=None,
        sticky=False,
        target=None,
        action=None,
        params=None,
    ):
        title = title or _("Information")
        self._notify_channel(INFO, message, title, sticky, target, action, params)

    def notify_default(
        self,
        message="Default message",
        title=None,
        sticky=False,
        target=None,
        action=None,
        params=None,
    ):
        title = title or _("Default")
        self._notify_channel(DEFAULT, message, title, sticky, target, action, params)

    def _notify_msg_with_data(self, title='', message='', model='', res_id='', partner_ids=None):
        message_id = self.env['mail.message'].create({
                        'subject': title,
                        'model': model,
                        'res_id': res_id,
                        'message_type': 'notification',
                        'subtype_id': self.env.ref('mail.mt_comment').id,
                        'body': message,
                        'partner_ids': [(6, 0, partner_ids.ids)],
                    })
        noti_vals = []
        for partner in partner_ids:
            noti_vals.append({
               'mail_message_id': message_id.id,
               'notification_type': 'inbox',
               'res_partner_id': partner.id,
           })
        noti_val = [(0, 0, l) for l in noti_vals]
        if noti_val:
            message_id.write({'notification_ids': noti_val})

    def _notify_channel(
        self,
        type_message=DEFAULT,
        message=DEFAULT_MESSAGE,
        title=None,
        sticky=False,
        target=None,
        action=None,
        params=None,
        model='',
        res_id='',
    ):
        # if not (self.env.user._is_admin() or self.env.su) and any(
        #     user.id != self.env.user.id for user in self
        # ):
        #     raise exceptions.UserError(
        #         _("Sending a notification to another user is forbidden.")
        #     )
        if not target:
            target = self.partner_id
        if action:
            action = clean_action(action, self.env)
        bus_message = {
            "type": type_message,
            "message": message,
            "title": title,
            "sticky": sticky,
            "action": action,
            "params": dict(params or []),
        }
        self._notify_msg_with_data(title=title, message=message, model=model, res_id=res_id, partner_ids=target)
        for partner in target:
            partner._bus_send(
                "web_notify",
                bus_message,
            )
