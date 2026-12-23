from odoo import api, fields, models, _
from odoo.exceptions import ValidationError
import ast


class ShowApproval(models.Model):
    _name = "show.approval"
    _description = "Show Approval"

    user_ids = fields.Many2many('res.users', string="Approvers", required=True, tracking=True)
    level = fields.Integer('Level', default=1)
    model = fields.Char('Model')
    res_id = fields.Integer('Res ID')
    done_approval_id = fields.Many2one('payment.approval', string="Approved.", compute='compute_done_approval_id')
    done_date = fields.Datetime('Approved Date', related='done_approval_id.create_date')

    def compute_done_approval_id(self):
        for rec in self:
            result = None
            done_id = self.env['payment.approval'].sudo().search(
                [('level', '=', rec.level), ('model', '=', rec.model), ('res_id', '=', rec.res_id)])
            if done_id:
                result = done_id[0].id
            rec.done_approval_id = result


class ApprovalMatrix(models.Model):
    _name = "approval.level.matrix"
    _inherit = ['mail.thread']
    _description = "Approval Matrix"

    name = fields.Char('Description')
    type = fields.Selection([('none', 'None'),
                             ('amount', 'Amount')], string='Status', default='amount', required=True)
    ir_model_id = fields.Many2one('ir.model', string="Model")
    ir_field_id = fields.Many2one('ir.model.fields', string="Pointer Field", domain="[('model_id', '=', ir_model_id)]")
    model_domain = fields.Char('Domain')
    company_id = fields.Many2one('res.company', string="Company", default=lambda self: self.env.company)
    active = fields.Boolean('Active', default=True)
    remark = fields.Char('Remark')
    line_ids = fields.One2many('payment.approval.matrix', 'approval_id', string="Matrix")

    @api.constrains('ir_model_id')
    def constrains_ir_model_id(self):
        if self.env['approval.level.matrix'].search([('ir_model_id', '=', self.ir_model_id.id), ('id', '!=', self.id),
                                                     ('model_domain', '=', self.model_domain)]):
            raise ValidationError('Duplicate Model')


class ApprovalPayment(models.Model):
    _name = "payment.approval.matrix"
    _inherit = 'mail.thread'
    _description = 'Payment Approval'

    user_id = fields.Many2one('res.users', string="Approver", tracking=True)
    user_ids = fields.Many2many('res.users', string="Approvers", required=True, tracking=True)
    min_amt = fields.Float('Min.', tracking=True)
    max_amt = fields.Float('Max.', tracking=True)
    remark = fields.Char('Remark')
    currency_id = fields.Many2one('res.currency', string="Currency", default=lambda self: self.env.company.currency_id)
    active = fields.Boolean('Active', default=True)
    company_id = fields.Many2one('res.company', string="Company", default=lambda self: self.env.company)
    level = fields.Integer('Level', default=1)
    approval_id = fields.Many2one('approval.level.matrix')

    def send_to_approval_mail(self, res_id, type):
        base_url = self.env['ir.config_parameter'].sudo().get_param('web.base.url')
        model = self.approval_id.sudo().ir_model_id.model

        if not model or not res_id:
            raise ValidationError("Invalid Mail Request")

        record = self.env[model].sudo().browse(int(res_id))

        if not record.exists():
            raise ValidationError("Approval document not found.")

        # Document Number
        document_no = record.display_name or record.name or str(res_id)

        # Customer / Vendor / Partner
        partner_name = ''
        if 'partner_id' in record._fields:
            partner = record.partner_id
            if partner:
                partner_name = partner.name

        mail_server_id = self.env['ir.mail_server'].sudo().search([], limit=1)

        base_url = f"{base_url}/web#id={res_id}&model={model}&view_type=form"

        user_ids = self.user_ids

        for user in user_ids:

            # Customer/Vendor HTML
            partner_html = ''
            if partner_name:
                partner_html = f"""
                    <p>
                        <strong>Customer/Vendor:</strong>
                        {partner_name}
                    </p>
                """

            message = f"""
                            <div>
                                <p style="padding-left:5px;">Dear {user.name}, </p>
                            </div>
                            <div style="padding-left: 20px;">
                            I would like to request your approval for the purchase of the following items required for Purchase Bill or Expense.

                                <p>
                                    <strong>Document No: {document_no}</strong>
                                </p>
                                {partner_html}
                            </div>
                            <div>
                            {base_url}
                            </div>
                            <div>
                                <p>If approved , we will proceed with the purchase process accordingly.
                                        Please let me know if you need any additional information.</p>
                            </div>
                            <div>
                                Thank you for your kind consideration.
                            </div>
                            <div style="padding-top:10px;">
                                <p>Best regards,</p>
                            </div> 
                            <div>
                            {str(self.env.user.name)}
                            </div>
            """

            if mail_server_id:
                template_id = self.env['mail.mail'].sudo().create({
                    'subject': 'Subject: Approval Request for Purchase Bill or Expense',
                    'body_html': message,
                    'recipient_ids': [(6, 0, user.partner_id.ids)],
                    'email_from': mail_server_id.smtp_user,
                    'email_to': user.partner_id.email,
                    'model': model,
                    'res_id': int(res_id),
                })

                template_id.send()

            # Notification
            url = f"/web#id={res_id}&model={model}&view_type=form"

            # Add Customer/Vendor only if available
            notification_partner = ''

            if partner_name:
                notification_partner = (
                    f"Customer/Vendor: <strong>{partner_name}</strong><br/>"
                )

            user.notify_info(
                title="Approval Matrix NOTIFICATION",
                message=(
                    f"<strong>Approval Required</strong><br/>"
                    f"Document No: <strong>{document_no}</strong><br/>"
                    f"{notification_partner}"
                    f"A new request is waiting for your action.Kindly review and proceed with approval.<br/>"
                    f"<a href='{url}' target='_blank'>👉 Open Approval</a>"
                ),
                sticky=False,
            )

        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': _('Information'),
                'type': 'warning',
                'message': _('Successfully sent Approval Mail or Notify'),
                'sticky': False,
                'next': {
                    'type': 'ir.actions.act_window_close'
                }
            }
        }

    @api.constrains('level')
    def constrains_level(self):
        for rec in self:
            if rec.level == 0:
                raise ValidationError('Invalid Level')

    @api.constrains('min_amt', 'max_amt')
    def constrains_amount(self):
        for rec in self:
            if rec.max_amt > 0.0 and rec.min_amt > rec.max_amt:
                raise ValidationError('Min Amount must be less then Max Amount.')

    def inner_check(self, checks, model, res_id):
        select_check = []
        if not checks:
            return checks
        for check in checks:
            if check.model_domain:
                domain = ast.literal_eval(check.model_domain)
                if domain:
                    domain += [('id', '=', res_id)]
                    if self.env[model].search(domain):
                        select_check.append(check)
            else:
                select_check.append(check)
        if select_check:
            return select_check[0]
        else:
            return select_check

    def check(self, kwargs):
        # Check 1 => To search current model approval matrix
        # Check 2 => To Check amount depend on approval matrix
        # Check 3 => To Check Level
        # In this Case,
        # if not pass Check 1 => Not Defined Approval Matrix For this Model
        # if not pass Check 2 => Current User Not allow to continue. process will break.
        # if not Check 3 => Final Approve will happen.

        # Mandatory Data Collect
        amount = kwargs.get('amount')
        currency_id = kwargs.get('currency_id')
        model = kwargs.get('model')
        method = kwargs.get('method')
        res_id = kwargs.get('res_id')
        date = kwargs.get('date')
        mode = kwargs.get('mode')
        # Check 1
        # check_1 = self.env['approval.level.matrix'].search([('ir_model_id.model', '=', model)])
        model_id = self.env['ir.model'].sudo().search(
            [('model', '=', model)],
            limit=1,
        ).id

        check_1 = self.env['approval.level.matrix'].search([
            ('ir_model_id', '=', model_id),
        ]) if model_id else self.env['approval.level.matrix']

        if check_1:
            check_1 = self.inner_check(check_1, model, res_id)
            if check_1:
                if not method or not res_id or not date and not model:
                    raise ValidationError('Invalid Action to Done .')
                if check_1.model_domain:
                    domain = ast.literal_eval(check_1.model_domain)
                    if not self.env[model].search(domain):
                        return {}
                if mode == 'get_to_approve_info':
                    return check_1
                if amount > -1:
                    wizard_id = self.env['payment.approval'].search([('model', '=', model), ('res_id', '=', res_id)],
                                                                    order='id desc', limit=1)
                    level = wizard_id.level if wizard_id else 0
                    if currency_id:
                        if currency_id != self.env.company.currency_id:
                            # Different foreign currencies.
                            amount = currency_id._convert(
                                amount,
                                self.env.company.currency_id,
                                self.env.company,
                                date,
                            )

                    check_2 = None
                    check_3 = None
                    next_level_check = None
                    if check_1 and check_1.line_ids:

                        # Check 2
                        check_2 = check_1.line_ids.filtered(lambda x: x.active and x.level > level).sorted(
                            key=lambda x: x.level)

                        if check_2:
                            if check_2[0].approval_id.type == 'amount':
                                check_2 = check_1.line_ids.filtered(lambda x: x.id in check_2.ids and ((
                                                                                                                   amount >= x.min_amt and amount <= x.max_amt and x.max_amt > 0 and x.min_amt <= x.max_amt) or (
                                                                                                                   amount >= x.min_amt and x.max_amt == 0.0))).sorted(
                                    key=lambda x: x.level)

                            next_level_check = check_2[1] if len(check_2) > 1 else None

                            # if amount == 0, approval must be continue with level.
                            if amount == 0.0:
                                check_2 = check_2.filtered(lambda x: x.active and x.level == level + 1).sorted(
                                    key=lambda x: x.level)

                            check_3 = check_1.line_ids.filtered(lambda
                                                                    x: x.id in check_2.ids and self.env.user.id in x.user_ids.ids and x.level == level + 1).sorted(
                                key=lambda x: x.level)

                            if not check_3:
                                return {
                                    'result': 'fail',
                                    'msg': 'You are not allow to approve this Request.'
                                }
                            pre_action = {
                                'type': 'ir.actions.act_window',
                                'name': _('Approver ' + str(level + 1)),
                                'res_model': 'payment.approval',
                                'view_mode': 'form',
                                'context': {
                                    'next_level': True if next_level_check else False,
                                    'default_next_level_id': next_level_check[0].id if next_level_check else None,
                                    'default_amount': amount,
                                    'default_level': check_3[0].level,
                                    'default_model': model,
                                    'default_res_ids': [res_id],
                                    'default_action': f'self.env["{model}"].browse({res_id}).with_context(rollback=True).{method}()'
                                },
                                'target': 'new',
                                'views': [
                                    (self.env.ref('payment_approval_matrix.view_payment_approval_wizard').id, 'form')],
                            }
                            if mode == 'only_status':
                                return {
                                    'approval_id': check_2[0],
                                    'level': level + 1,
                                    'action': pre_action,
                                }
                            return pre_action
                        else:
                            return {
                                'result': 'fail',
                                'msg': 'You are not allow to approve this Request.'
                            }

        return {}
