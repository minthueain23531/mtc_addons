from odoo import api, fields, models, _
from odoo.exceptions import ValidationError


class PaymentApproval(models.Model):
    _name = 'payment.approval'
    _rec_name = 'create_uid'
    _description = "Payment Approval"

    amount = fields.Float('Amount')
    level = fields.Integer('Level')
    model = fields.Char('Model')
    res_id = fields.Integer('ID')
    action = fields.Char('')
    info_text = fields.Char('Info Text', readonly=True)
    next_level = fields.Char('Next Level', readonly=True)
    next_level_id = fields.Many2one('payment.approval.matrix')
    signature = fields.Binary('Signature', required=True)
    remark = fields.Text('Remark', required=True)
    active = fields.Boolean(default=True)
    company_id = fields.Many2one('res.company', string="Company", default=lambda self: self.env.company)

    @api.model
    def default_get(self, fields_list):
        values = super().default_get(fields_list)
        if 'res_id' in fields_list and not values.get('res_id'):
            res_ids = self.env.context.get('default_res_ids') or []
            if res_ids:
                values['res_id'] = res_ids[0]
        return values

    @api.onchange('amount', 'level', 'model')
    def set_info_text(self):
        self.info_text = (
            "Approver have reviewed your request for following documents and I am pleased to inform you that it has been approved.\n"
            f"Approval Level is {self.level}"
        )
        if self.env.user.sign_signature:
            self.signature = self.env.user.sign_signature

        self.next_level = 'Next Approval is remaining' if self._context.get('next_level') else ''

    def sent_msg(self, val):
        if self.model and self.res_id:
            res_id = self.env[self.model].browse(int(self.res_id))
            if res_id:
                if self.signature:
                    attachment = self.env['ir.attachment'].create({
                        'name': 'Approval Signature',
                        'type': 'binary',
                        'datas': self.signature,
                        'mimetype': 'image/png',  # Assuming the signature is a PNG image
                        'res_model': self.model,
                        'res_id': int(self.res_id),
                    })
                res_id.message_post(body=val,  attachment_ids=(attachment.id,))
                res_id.message_post(body=f"Remark : {self.remark}")

    @api.constrains('signature', 'remark', 'action')
    def constrains_action(self):
        if not self.action:
            raise ValidationError('Invalid Action!')

    def action_approve(self):
        try:
            record_id = self.env[self.model].browse(self.res_id)
            if record_id:
                if not self._context.get('next_level'):
                    record_id.approval_status = 'Done'
                    self.sent_msg('Final Approved')
                else:
                    record_id.approval_status = 'Level ' + str(self.level) + ' Approved'
                    if self.next_level_id:
                        self.next_level_id.send_to_approval_mail(self.res_id, '')
                    self.sent_msg(str(record_id.approval_status))
                    notification = {
                        'type': 'ir.actions.client',
                        'tag': 'display_notification',
                        'params': {
                            'title': _('Warning'),
                            'type': 'warning',
                            'message': _('Other Approval Level Remain.'),
                            'sticky': True,
                            'next': {'type': 'ir.actions.act_window_close'},
                        }
                    }
                    return notification

            return eval(self.action)
        except Exception as e:
            self.env.cr.rollback()
            self.unlink()
            return {
                    "type": "ir.actions.client",
                    "tag": "display_notification",
                    "params": {
                        "notifyType": "danger",
                        "message": _("An error occurred while approving. Please contact the developer.\n[Error Detail]\n%s") % e,
                        "sticky": False,
                        "next": {"type": "ir.actions.act_window_close"},
                    }
                }

    def action_reject(self):
        try:
            record_id = self.env[self.model].browse(self.res_id)

            if record_id:
                record_id.approval_status = 'Rejected By ' + str(self.level) + ' [ ' + self.env.user.name + ' ]'

                if 'state' in record_id._fields:
                    state_field = record_id._fields['state']
                    valid_states = [s[0] for s in state_field.selection]
                    if 'reject' in valid_states:
                        record_id.state = 'reject'

                self.sent_msg('Record is Rejected')
                notification = {
                    'type': 'ir.actions.client',
                    'tag': 'display_notification',
                    'params': {
                        'title': _('Warning'),
                        'type': 'warning',
                        'message': _('Approval Request Rejected.'),
                        'sticky': False,
                        'next': {'type': 'ir.actions.act_window_close'},
                    }
                }

                return notification

            return eval(self.action)
        except Exception as e:
            return {
                    "type": "ir.actions.client",
                    "tag": "display_notification",
                    "params": {
                        "notifyType": "danger",
                        "message": _("Error Occur while Reject. Please contact to Developer"),
                        "sticky": False,
                        "next": {"type": "ir.actions.act_window_close"},
                    }
                }
