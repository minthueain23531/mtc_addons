from odoo import models, fields
from datetime import datetime
# from odoo.addons.payment_approval_matrix.matrix_checker import get_matrix_checker, get_matrix_sent, \
#     create_to_approve_matrix, get_approved_info

class ReportHelperMixin(models.AbstractModel):
    _name = 'report.helper.mixin'
    _description = 'Helper Mixin for report names'

    def _get_print_time_str(self):
        """Return current datetime in user's timezone for report filenames"""
        user_tz = self.env.user.tz or 'UTC'
        utc_dt = datetime.utcnow()
        local_dt = fields.Datetime.context_timestamp(self, utc_dt)
        return local_dt.strftime("%Y%m%d")

    def get_action_user(self, old, new):
        """
        Returns the user who changed state from old → new
        Can be used in any model that tracks state changes in mail.tracking.value
        """
        self.ensure_one()

        tracking = self.env['mail.tracking.value'].sudo().search(
            [
                ('mail_message_id.res_id', '=', self.id),
                ('mail_message_id.model', '=', self._name),
                ('old_value_char', '=', old),
                ('new_value_char', '=', new),
            ],
            order='id desc',
            limit=1
        )

        if tracking:
            msg = tracking.mail_message_id
            user = msg.create_uid
            return {
                'user': user,
                'date': msg.create_date,
                'user_id': user.id,
            }

        return {
            'user': False,
            'date': False,
            'user_id': False,
        }

    def get_approved_users_by_level(self):
        # approvals = get_approved_info(self)
        approvals = self.env['dam.step']._get_dam_steps(self, domain=None)

        result = {}

        for rec in approvals:
            level = rec.level
            user = rec.create_uid

            if not user:
                continue

            key = f'level_{level}'

            result[key] = {
                'id': rec.id,
                'name': user.name,
                'date': rec.create_date.strftime('%d/%m/%Y') if rec.create_date else '',
                'signature': rec.signature,
            }

        return result


