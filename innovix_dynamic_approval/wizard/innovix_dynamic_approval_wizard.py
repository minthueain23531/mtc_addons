from odoo import api, fields, models, _
from odoo.exceptions import UserError

class InnovixDynamicApprovalWizard(models.TransientModel):
    _name = 'innovix.dynamic.approval.wizard'
    _description = 'InnovixDynamicApprovalWizard'

    signature = fields.Binary('Signature', required=True)
    remark = fields.Text('Remark',required=True)

    @api.model
    def default_get(self, fields_list):
        res = super().default_get(fields_list)
        if self.env.user.sign_signature:
            res['signature'] = self.env.user.sign_signature
        return res

    def action_approve(self):
        context = self.env.context
        active_model = context.get('active_model')
        active_id = context.get('active_id')
        record = self.env[active_model].browse(active_id)
        data = record._innovix_dynamic_approval()

        #         add chatter in signature
        # Add the signature to the chatter as an attachment
        if self.signature:
            # Attach the signature as a binary attachment
            attachment = self.env['ir.attachment'].create({
                'name': 'Approval Signature',
                'type': 'binary',
                'datas': self.signature,
                'mimetype': 'image/png',  # Assuming the signature is a PNG image
                'res_model': active_model,
                'res_id': active_id,
            })

            # Post a message to the chatter with the signature attachment
            record.message_post(
                body=data['effect']['message'],
                attachment_ids=(attachment.id,)
            )
            record.message_post(body=f"Remark : {self.remark}")
        return data

    def action_reject(self):
        context = self.env.context
        active_model = context.get('active_model')

        if active_model != 'purchase.supplier.comparison':
            raise UserError(_("You are not allowed to reject records of this model."))

        active_id = context.get('active_id')
        record = self.env[active_model].browse(active_id)

        # Your reject logic here
        record.state = 'reject'
        record.picked_purchase_requisition_id.write({'state': 'reject'})

        return {'type': 'ir.actions.act_window_close'}
