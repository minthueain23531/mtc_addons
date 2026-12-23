from odoo import _, api, fields, models
from odoo.exceptions import ValidationError


class RealizedGainLossTransfer(models.Model):
    _name = 'realized.account.transfer'
    _description = "Realized Gain Loss Transfer"

    date = fields.Date(string="Date", required=True, default=fields.Date.context_today)
    journal_id = fields.Many2one('account.journal', string="Journal", required=True, default=lambda self: self.env.company.currency_exchange_journal_id)
    source_account_id = fields.Many2one('account.account', string="Source Account", required=True, check_company=True, domain="[('deprecated', '=', False), ('account_type', '=', 'asset_current')]")
    dest_account_id = fields.Many2one('account.account', string="Destination Account", check_company=True, domain="[('deprecated', '=', False), ('account_type', 'in', ['income', 'expense', 'income_other'])]")
    company_id = fields.Many2one('res.company', default=lambda self: self.env.company, string="Company")
    is_done = fields.Boolean(string="Is done", default=False)
    info_text = fields.Char(string="Info text", compute='_compute_info')

    @api.onchange("journal_id")
    def onchange_journal_id(self):
        self.source_account_id = self.journal_id.default_account_id.id if self.journal_id.default_account_id else False

    @api.depends('date', 'journal_id', 'source_account_id')
    def _compute_info(self):
        for rec in self:
            balance = rec.get_balance()
            warning = rec._get_configuration_warning()
            if warning:
                rec.info_text = warning
                rec.dest_account_id = False
                continue

            rec.info_text = f"Current Balance is {balance}" if balance else ''
            destination_account = rec._get_destination_account(balance=balance)
            rec.dest_account_id = destination_account.id if destination_account else False

    def _get_configuration_warning(self):
        self.ensure_one()
        if not self.company_id.realized_gain_account_id or not self.company_id.realized_loss_account_id:
            return _("Please define Gain and Loss accounts in Accounting Settings.")
        return ''

    def _get_destination_account(self, balance=None):
        self.ensure_one()
        if balance is None:
            balance = self.get_balance()
        if balance == 0.0:
            return False

        if balance > 0.0:
            return self.company_id.realized_loss_account_id
        return self.company_id.realized_gain_account_id

    def get_balance(self):
        if not all((self.date, self.source_account_id)):
            return 0.0

        data = self.env['account.move.line'].read_group(
            domain=[
                ('move_id.state', '=', 'posted'),
                ('date', '<=', self.date),
                ('account_id', '=', self.source_account_id.id),
                ('company_id', '=', self.company_id.id),
            ],
            fields=['balance:sum'],
            groupby=[]
        )
        balance = data[0].get('balance', 0.0) if data else 0.0
        return balance

    def set_dest_account_id(self):
        for rec in self:
            destination_account = rec._get_destination_account()
            rec.dest_account_id = destination_account.id if destination_account else False

    def _validate_configuration(self):
        self.ensure_one()
        if not self.company_id.realized_gain_account_id or not self.company_id.realized_loss_account_id:
            raise ValidationError(_("Please define Realized Gain and Loss accounts in Accounting Settings."))

    def action_transfer(self):
        moves = self.env['account.move']
        for rec in self:
            if not all((rec.date, rec.journal_id, rec.source_account_id)):
                raise ValidationError(_("Some mandatory fields are missing"))
            # line_ids = self.env['account.move.line'].search([('move_id.state', '=', 'posted'), ('date', '<=', rec.date), ('account_id', '=', rec.source_account_id.id), ('company_id', '=', rec.company_id.id)])
            # balance = sum(line_ids.mapped('balance'))
            balance = rec.get_balance()
            if balance == 0.0:
                continue
            rec._validate_configuration()
            destination_account = rec._get_destination_account(balance=balance)
            if not destination_account:
                raise ValidationError(_("Please define Gain and Loss accounts in Accounting Settings."))
            moves += self.env['account.move'].create({
                'move_type': 'entry',
                'journal_id': rec.journal_id.id,
                'date': rec.date or fields.Date.today(),
                'realized_gain_loss_id': rec.id,
                'line_ids': [
                    (0, 0, {
                        'account_id': rec.source_account_id.id,
                        'debit': balance*-1 if balance < 0 else 0.0,
                        'credit': balance if balance > 0 else 0.0,
                        'name': 'Realized Gain Loss Transfer',
                    }),
                    (0, 0, {
                        'account_id': destination_account.id,
                        'debit': balance if balance > 0 else 0.0,
                        'credit': balance*-1 if balance < 0 else 0.0,
                        'name': 'Realized Gain Loss Transfer',
                    }),
                ],
            })

        if moves:
            moves.action_post()
            moves.realized_gain_loss_id.set_done()
            if len(moves) == 1:
                action = {
                    'type': 'ir.actions.act_window',
                    'name': _('Realized Gain Loss Entry'),
                    'res_model': 'account.move',
                    'res_id': moves.id,
                    'view_mode': 'form',
                    'target': 'current',
                }
            else:
                action = {
                    "name": _("Realized Gain Loss Entry"),
                    "type": "ir.actions.act_window",
                    "res_model": "account.move",
                    "view_type": "list",
                    "view_mode": "list,form",
                    "domain": [('id', 'in', moves.ids)],
                }

        else:
            raise ValidationError(_("Nothing Left to Generate..."))
        return action

    @api.constrains('date', 'journal_id', 'source_account_id', 'dest_account_id', 'company_id')
    def _check_date_transfer(self):
        is_duplicate = self.env['realized.account.transfer'].search([('date', '>=', self.date), ('source_account_id', '=', self.source_account_id.id), ('is_done', '=', True), ('id', '!=', self.id)], limit=1)
        if is_duplicate:
            raise ValidationError(_('Transfer already exists for the selected date'))

    def set_done(self):
        for rec in self:
            rec.is_done = True
