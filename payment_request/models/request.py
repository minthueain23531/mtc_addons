from odoo import models, fields, api, _
from odoo.exceptions import ValidationError
from datetime import date
from odoo.addons.report_xlsx_helper.models.report_helper import ReportHelperMixin


class PaymentRequest(models.Model,ReportHelperMixin):
    _name = "payment.request"
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _description = 'Payment Request'
    _order = 'schedule_date desc'

    name = fields.Char(string='Sr No.', tracking=True, copy=False, default='New')
    desc = fields.Char('Description')
    employee_id = fields.Many2one('hr.employee', string="Request Person", tracking=True, required=True, copy=False,
                                  default=lambda self: self.env.user.employee_id)
    partner_id = fields.Many2one('res.partner', string="Partner")
    schedule_date = fields.Datetime(string='Request Date', tracking=True, required=True)
    department_id = fields.Many2one('hr.department', string="Department", related='employee_id.department_id')
    note = fields.Text('Note.', tracking=True)
    dead_date = fields.Date('Due Date')
    payment_type = fields.Selection(
        [('cash', 'Cash Transfer'), ('bank', 'Bank Transfer'), ('cheque', 'Cheque Transfer')],
        string='Payment Term',
        default='cash')
    team_id = fields.Many2one('crm.team', string="Sales Team")
    # request_type = fields.Many2one('payment.request.type', string="Type")
    request_line = fields.One2many('payment.request.line', 'request_id', string="Request Line")
    state = fields.Selection([('draft', 'Draft'),
                              ('requested', 'Requested'),
                              ('reviewed', 'Reviewed'),
                              ("hod_approve", "HOD Approved"),
                              ('cancel', 'Cancel'),
                              ('reject', 'Rejected'),
                              ('approved', 'Approved'),
                              ('finance_approve', 'Finance Approved'),
                              ('cfo_approve', 'CFO/Finance Approved'),
                              ('ceo_approve', 'CEO/Chairman Approved'),
                              ('final_approve', 'Final Approved')],
                             string='Status', default='draft', copy=False, index=True, readonly=True, store=True,
                             tracking=True)
    company_id = fields.Many2one(
        'res.company',
        string='Company',
        required=True,
        default=lambda self: self.env.company,
        index=True,
    )

    amount_base_total = fields.Monetary('Total (Base)',
                                        compute='_compute_amount_base_total',
                                        currency_field='company_currency_id',
                                        store=True,
                                        )
    amount_due = fields.Monetary(
        string='Balance Payment',
        currency_field='currency_id',
        compute='_compute_amount_due',
        store=True,
        index=True,
    )
    po_amount_total = fields.Float('PO Amount Total', store=True, compute='compute_po_amount_total')
    need_level_1_approve = fields.Boolean('Need Level One', compute='_compute_check_level')
    need_level_2_approve = fields.Boolean('Need Level Two', compute='_compute_check_level')
    generate_type = fields.Selection([('customer', 'Customer'), ('vendor', 'Vendor')], string='Voucher Type',
                                     default='vendor')
    payment_state = fields.Selection(
        selection=[
            ('draft', 'Draft'),
            ('partial', 'Partial'),
            ('full', 'Full'),
        ],
        string='Payment State',
        compute='_compute_payment_state',
        store=True,
        index=True,
    )
    has_request_to_cancel = fields.Boolean('Requested To Cancel.')
    is_request_user = fields.Boolean('Is Request User', compute='compute_is_request_user')
    # type = fields.Selection(
    #     [
    #         ('customer', 'Customer'),
    #         ('supplier', 'Supplier'),
    #         ('expense', 'Expense'),
    #         ('advance', 'Advance')
    #     ],
    #     string='Type',
    #     default='supplier',
    #     required=True,
    # )
    type = fields.Selection(
        selection=lambda self: self._get_type_selection(),
        string="Type",
        required=True,
    )
    currency_id = fields.Many2one('res.currency', 'Currency', required=True,
                                  default=lambda self: self.env.company.currency_id.id)
    company_currency_id = fields.Many2one('res.currency', 'Company Currency',
                                          default=lambda self: self.env.company.currency_id.id)
    sub_type = fields.Selection([('deposit', 'Deposit'), ('other', 'Direct Payment')], string='Sub Type',
                                default='deposit')
    actual_payment = fields.Monetary(compute='get_actual_payment', string="Actual Payment",
                                  currency_field='currency_id')
    ref_info = fields.Char('Reference Info')
    order_type_id = fields.Many2one('order.type', string='Order Type')
    sale_count = fields.Integer(compute="_compute_counts", string="Sale Orders")
    purchase_count = fields.Integer(compute="_compute_counts", string="Purchase Orders")
    invoice_count = fields.Integer(compute="_compute_counts", string="Invoices")
    bill_count = fields.Integer(compute="_compute_counts", string="Bills")
    expense_created = fields.Boolean('Expense Created', compute="_compute_expense_advance_created", store=False)
    advance_created = fields.Boolean('Advance Created', compute="_compute_expense_advance_created", store=False)
    hide_review_btn = fields.Boolean(compute='compute_hide_review_btn')
    hide_hod_approve_btn = fields.Boolean(compute='compute_hide_hod_approve_btn')
    hide_finance_approve_btn = fields.Boolean(compute='compute_hide_finance_approve_btn')
    analytic_distribution = fields.Json(
        'Analytic Distribution',related='department_id.analytic_distribution'
    )
    analytic_precision = fields.Integer(default=2)
    change_amt = fields.Integer(default=0)
    budget_type = fields.Selection([('budget', 'Budget'), ('non_budget', 'Non Budget')], string='Budget')
    advance_type = fields.Selection([
        ('travelling', 'Travelling'),
        ('event', 'Event'),
        ('other_specify', 'Other Specify'),
    ], string='Advance Type')
    payment_request_type = fields.Selection([
        ('expense', 'Expense'),
        ('material', 'Material'),
        ('fixed_asset', 'Fixed Assets'),
    ], string='Advance Type')
    useful_life = fields.Char(string='Useful Life')
    other_type = fields.Char(string='Other')
    urgency = fields.Selection([
        ('immediate', 'Immediate Care'),
        ('normal', 'Normal Care')
    ], string='Urgency')
    payment_method= fields.Selection([
        ('cash', 'Cash'),
        ('credit', 'Credit Purchase'),('prepayment', 'Prepayment')], string='Payment Method')
    project_name = fields.Char(string='Project Name')
    amount_total = fields.Monetary('Total', currency_field='currency_id', compute='compute_amount_total', store=True)
    show_type = fields.Boolean(
        string='Is Type',
        compute='_compute_show_type',
        store=False
    )
    po_reference_no = fields.Char(string='PO Reference Number')
    grn_reference_no = fields.Char(string='GRN Reference Number')
    payment_category_id = fields.Many2one('payment.category',string='Payment Category')
    can_reject = fields.Boolean(
        compute='_compute_can_reject'
    )

    @api.depends(
        'state',
        'is_request_user',
        'hide_review_btn',
        'hide_hod_approve_btn',
        'need_level_1_approve',
        'need_level_2_approve',
    )
    def _compute_can_reject(self):
        for rec in self:
            can_reject = False

            if rec.state == 'requested':
                can_reject = rec.is_request_user

            elif rec.state == 'reviewed':
                can_reject = not rec.hide_review_btn

            elif rec.state == 'hod_approve':
                can_reject = not rec.hide_hod_approve_btn

            elif rec.state == 'approved':
                can_reject = self.env.user.has_group(
                    'hr_internal.group_finance_manager_final_approver'
                )

            elif rec.state == 'finance_approve':
                can_reject = (
                        rec.need_level_1_approve
                        and self.env.user.has_group(
                    'account.group_account_invoice'
                )
                )

            elif rec.state == 'cfo_approve':
                can_reject = (
                        rec.need_level_2_approve
                        and self.env.user.has_group(
                    'account.group_account_invoice'
                )
                )

            rec.can_reject = can_reject


    @api.depends('request_line', 'request_line.amount')
    def compute_amount_total(self):
        for rec in self:
            rec.amount_total = sum(rec.request_line.mapped('amount'))

    @api.depends('request_line.balance')
    def _compute_amount_due(self):
        for rec in self:
            rec.amount_due = sum(
                rec.request_line.filtered(
                    lambda line: line.balance > 0.0
                ).mapped('balance')
            )


    @api.onchange('type')
    def onchange_type(self):
        if self.type == 'customer':
            self.sub_type = 'other'
        elif self.type in ('expense','advance' ):
            self.sub_type = ''

    @api.depends('type', 'sub_type')
    def _compute_show_type(self):
        for rec in self:
            rec.show_type = (
                (rec.type in ('customer', 'supplier') and rec.sub_type == 'other')
                or rec.type == 'expense'
            )

    @api.onchange('branch_id')
    def _onchange_branch_id(self):
        if self.branch_id:
            self.analytic_distribution = self.branch_id.analytic_distribution

    def compute_hide_review_btn(self):
        for rec in self:
            rec.hide_review_btn = not rec.employee_id.coach_id == self.env.user.employee_id

    def compute_hide_hod_approve_btn(self):
        for rec in self:
            rec.hide_hod_approve_btn = not rec.employee_id.department_id.manager_id == self.env.user.employee_id

    def compute_hide_finance_approve_btn(self):
        for rec in self:
            rec.hide_finance_approve_btn = (
                    rec.employee_id.department_id.manager_id != self.env.user.employee_id
            )

    def action_hod_approve(self):
        if self.generate_type == 'customer' and self.type == 'customer':
            self.write({'state': 'approved'})
        else:
            self.write({'state': 'hod_approve'})

    def _compute_expense_advance_created(self):
        """
        Compute method to check if expense or advance has already been created
        for this payment request.
        """
        for rec in self:
            expense_sheets = self.env['hr.expense.sheet'].search([
                ('payment_request_id', '=', rec.id)
            ])
            rec.expense_created = any(sheet.advance == False for sheet in expense_sheets)
            rec.advance_created = any(sheet.advance == True for sheet in expense_sheets)

    def write(self, vals):
        if 'currency_id' in vals:
            res = super().write(vals)
            if self.request_line:
                raise ValidationError('Editing the currency is not allowed once the transaction exists.')
            return res
        return super().write(vals)

    def _compute_counts(self):
        for rec in self:
            lines = rec.request_line
            rec.sale_count = len(lines.mapped("sale_ids"))
            rec.purchase_count = len(lines.mapped("purchase_ids"))
            rec.invoice_count = len(lines.mapped("invoice_ids"))
            rec.bill_count = len(lines.mapped("move_ids"))

    def action_open_sales(self):
        self.ensure_one()
        sale_ids = self.request_line.mapped("sale_ids").ids
        return {
            'name': 'Sale Orders',
            'type': 'ir.actions.act_window',
            'res_model': 'sale.order',
            'view_mode': 'list,form',
            'domain': [('id', 'in', sale_ids)],
        }

    def action_open_purchases(self):
        self.ensure_one()
        purchase_ids = self.request_line.mapped("purchase_ids").ids
        return {
            'name': 'Purchase Orders',
            'type': 'ir.actions.act_window',
            'res_model': 'purchase.order',
            'view_mode': 'list,form',
            'domain': [('id', 'in', purchase_ids)],
        }

    def action_open_invoices(self):
        self.ensure_one()
        invoice_ids = self.request_line.mapped("invoice_ids").ids
        return {
            'name': 'Invoices',
            'type': 'ir.actions.act_window',
            'res_model': 'account.move',
            'view_mode': 'list,form',
            'domain': [('id', 'in', invoice_ids)],
        }

    def action_view_refund_payment(self):
        self.ensure_one()
        payments = self.env['account.payment']
        for i in self.request_line:
            payments += i.get_refund_payments()
        return {
            'name': 'Refund Payment (s)',
            'type': 'ir.actions.act_window',
            'res_model': 'account.payment',
            'view_mode': 'list,form',
            'domain': [('id', 'in', payments.ids)],
        }

    def action_open_bills(self):
        self.ensure_one()
        bill_ids = self.request_line.mapped("move_ids").ids
        return {
            'name': 'Vendor Bills',
            'type': 'ir.actions.act_window',
            'res_model': 'account.move',
            'view_mode': 'list,form',
            'domain': [('id', 'in', bill_ids)],
        }

    @api.model
    def _get_type_selection(self):
        """Return dynamic selection options for `type` field."""
        if self.env.context.get("generate_type") == "customer":
            return [
                ('customer', 'Customer'),
            ]
        else:
            return [
                ('customer', 'Customer'),
                ('supplier', 'Supplier'),
                ('expense', 'Expense'),
                ('advance', 'Employee Advance'),
            ]

    # @api.depends('change_amt', 'state', 'type', 'amount_base_total')
    def get_actual_payment(self):
        amount = 0.0
        for rec in self:
            if rec.ids and rec.state == 'final_approve':
                rec_id = rec.ids[0]
                payment_ids = self.env['account.payment'].search(
                    [('payment_request_ids', 'in', rec_id), ('state', '=', 'paid')])
                if rec.type in ['customer', 'supplier'] and rec.sub_type in ['deposit']:
                    if payment_ids:
                        pr_balance = 0.0
                        for i in payment_ids:
                            pr_balance += i.get_pr_balance()
                        origin_amt = sum(payment_ids.mapped('amount'))
                        amount = origin_amt - pr_balance
                        # amount = rec.amount_base_total - pr_balance
                        # if rec.type in ['customer', 'supplier'] and rec.sub_type in ['deposit']:
                        #     amount = pr_balance
                        # else:
                        #     amount = rec.amount_total - pr_balance
                    else:
                        amount = 0.0
                else:
                    amount = sum(payment_ids.mapped('amount'))
            rec.actual_payment = amount
            rec.change_amt = rec.change_amt + 1
        return amount

    def get_actual_balance(self):
        amount = 0.0
        for rec in self:
            amount += rec._compute_amount_base_total() - rec.get_actual_payment()
        return amount

    # @api.constrains('type', 'sub_type')
    # def recall_reset_sub_type(self):
    #     self.reset_sub_type()

    # @api.onchange('type', 'sub_type')
    # def reset_sub_type(self):
    #     for rec in self:
    #         if rec.type != 'supplier':
    #             rec.sub_type = 'deposit'
    # @api.constrains('sub_type')
    # def limit_field_value(self):
    #     for rec in self:
    #         if rec.type == 'customer' and rec.sub_type == 'deposit':
    #             raise ValidationError("Not Support Customer Deposit Feature")

    @api.constrains('request_line')
    def check_request_line(self):
        if not self.request_line:
            raise ValidationError("Please Fill Request Line.")

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('generate_type') == 'vendor':
                vals['name'] = self.env['ir.sequence'].next_by_code(
                    'payment.request'
                ) or _('New')
            else:
                vals['name'] = self.env['ir.sequence'].next_by_code(
                    'payment.request.cd'
                ) or _('New')

        return super().create(vals_list)

    def unlink(self):
        for record in self:
            if record.state not in ['draft']:
                raise ValidationError("Can not remove in Final Approve.")
            for i in record.request_line:
                i.unlink()
        return super().unlink()

    @api.constrains('generate_type', 'sub_type', 'request_line.move_ids', 'request_line.purchase_ids',
                    'request_line.invoice_ids', 'request_line.sale_ids', 'state')
    def check_contra_on_type(self):
        for rec in self:
            if self.sub_type == 'other':
                to_alert = None
                if rec.type == 'supplier':
                    to_alert = self.request_line.filtered(lambda x: not x.move_ids and not x.purchase_ids)
                else:
                    to_alert = self.request_line.filtered(lambda x: not x.invoice_ids and not x.sale_ids)
                if to_alert:
                    raise ValidationError('Transaction Entry must be fill.')

    # @api.constrains('state')
    # def check_required_value(self):
    #     for rec in self:
    #         if rec.state in ['final_approve']:
    #             if rec.type in ['supplier'] and self.request_line.filtered(lambda x: not x.move_ids and not x.purchase_ids):
    #                 raise ValidationError("Invalid Movement. Need Purchase or Bill")

    def compute_is_request_user(self):
        for rec in self:
            rec.is_request_user = True if rec.env.user.employee_id == rec.employee_id else False

    def action_view_payment(self):
        self.ensure_one()

        line_ids = self.request_line.filtered(lambda x: x.payment_id)
        payments = line_ids.payment_id

        action = {
            'name': _('Payments'),
            'type': 'ir.actions.act_window',
            'res_model': 'account.payment',
            'view_mode': 'list,form',
            # 'domain': [('id', 'in', payments.ids)],
            'domain': [('payment_request_ids', 'in', self.id)],
            'views': [
                (self.env.ref('account.view_account_supplier_payment_tree').id, 'list'),
                (self.env.ref('account.view_account_payment_form').id, 'form'),
            ],
        }
        return action


    def prepare_expense_datas(self, expense=False):
        if expense:
            expense_product_id = self.env.ref('hr_expense.product_product_no_cost')
        else:
            expense_product_id = self.env.ref('hr_expense_advance_clearing.product_emp_advance')
        new_lines = self.env['hr.expense']
        if expense_product_id:
            for line in self.request_line:
                val = {
                    'name': line.name,
                    'product_id': expense_product_id.id,
                    'total_amount_currency': line.amount,
                    'currency_id': line.currency_id.id,
                    'price_unit': line.amount,
                    'quantity': 1,
                    'payment_mode': 'company_account' if expense else 'own_account',
                    'employee_id': self.employee_id.id,
                    'analytic_distribution': self.analytic_distribution,
                    'branch_id': self.branch_id.id,
                }
                new_line = new_lines.create(val)  # Use create instead of new
                new_lines += new_line

        vals = {
            'default_name': self.desc,
            'default_expense_line_ids': [(6, 0, new_lines.ids)],  # Pass IDs using (6, 0, ids)
        }
        return vals

    def action_create_expense(self):
        self.ensure_one()
        expense_data = self.prepare_expense_datas(expense=True)
        values = {
            'name': self.name,
            'payment_request_id': self.id,
            'payment_mode': 'company_account',
            'advance': False,
            'employee_id': self.employee_id.id,
            'branch_id': self.branch_id.id,
        }
        if 'default_expense_line_ids' in expense_data:
            values['expense_line_ids'] = expense_data['default_expense_line_ids']
        expense = self.env['hr.expense.sheet'].create(values)
        return {
            'type': 'ir.actions.act_window',
            'name': _('Expense'),
            'res_model': 'hr.expense.sheet',
            'view_mode': 'form',
            'target': 'current',
            'res_id': expense.id,
        }

    def action_create_advance(self):
        self.ensure_one()
        advance_data = self.prepare_expense_datas(expense=False)
        values = {
            'name': self.name,
            'payment_request_id': self.id,
            'payment_mode': 'own_account',
            'advance': True,
            'employee_id': self.employee_id.id,
            'branch_id': self.branch_id.id,

        }
        if 'default_expense_line_ids' in advance_data:
            values['expense_line_ids'] = advance_data['default_expense_line_ids']
        advance = self.env['hr.expense.sheet'].create(values)
        return {
            'type': 'ir.actions.act_window',
            'name': _('Advance'),
            'res_model': 'hr.expense.sheet',
            'view_mode': 'form',
            'target': 'current',
            'res_id': advance.id,
        }

    def action_view_expense(self):
        self.ensure_one()
        # domain = [('id', 'in', line_ids.payment_id.ids)]
        domain = [('payment_request_id', '=', self.id)]
        context = {'default_payment_request_id': self.id, 'default_payment_mode': 'company_account',
                   'default_advance': False}
        context.update(self.prepare_expense_datas(expense=True))
        action = {
            'name': _('Expense'),
            'type': 'ir.actions.act_window',
            'res_model': 'hr.expense.sheet',
            'view_type': 'list',
            'view_mode': 'list,form',
            'context': context,
            'domain': domain,
        }
        return action

    def action_view_advance(self):
        self.ensure_one()
        # domain = [('id', 'in', line_ids.payment_id.ids)]
        domain = [('payment_request_id', '=', self.id)]
        context = {'default_payment_request_id': self.id, 'default_payment_mode': 'own_account',
                   'default_advance': True}
        context.update(self.prepare_expense_datas(expense=False))
        action = {
            'name': _('Advance'),
            'type': 'ir.actions.act_window',
            'res_model': 'hr.expense.sheet',
            'view_type': 'list',
            'view_mode': 'list,form',
            'context': context,
            'domain': domain,
        }
        return action

    @api.depends(
        'state',
        'request_line.balance',
    )
    def _compute_payment_state(self):
        Payment = self.env['account.payment']

        for rec in self:
            state = 'draft'

            line_ids = rec.request_line.filtered(
                lambda line: line.balance > 0.0
            )

            has_payment = Payment.search_count([
                ('payment_request_ids', 'in', rec.id),
            ]) > 0

            balance = sum(line_ids.mapped('balance'))

            if rec.state == 'final_approve' and has_payment:
                if balance == 0.0:
                    state = 'full'
                else:
                    state = 'partial'

            rec.payment_state = state


    def action_generate_payment(self):
        for rec in self:
            line_ids = rec.request_line.filtered(lambda x: not x.payment_id)
            line_ids.create_payment()

    @api.depends('amount_base_total')
    def _compute_check_level(self):
        for rec in self:
            level_1_domain = [('model_name', '=', 'payment.request'), ('level', '=', 1), ('active', '=', True)]
            level_2_domain = [('model_name', '=', 'payment.request'), ('level', '=', 2), ('active', '=', True)]
            level1_ids = self.env['approval.matrix'].search(level_1_domain)
            level1_ids = level1_ids.filtered(lambda x: (x.max_amt == 0 and rec.amount_base_total > x.min_amt) or (
                    (x.max_amt > 0.0 and x.min_amt > 0.0) and (x.min_amt <= rec.amount_base_total)))

            if level1_ids:
                level1_ids = level1_ids[0]
            level2_ids = None
            if level1_ids:
                level2_ids = self.env['approval.matrix'].search(level_2_domain)
                level2_ids = level2_ids.filtered(lambda x: (x.max_amt == 0 and rec.amount_base_total > x.min_amt) or (
                        (x.max_amt > 0.0 and x.min_amt > 0.0) and (x.min_amt <= rec.amount_base_total)))
                if level2_ids:
                    level2_ids = level2_ids[0]
            rec.need_level_1_approve = True if level1_ids else False
            rec.need_level_2_approve = True if level2_ids else False
            return level1_ids, level2_ids

    @api.depends('request_line', 'request_line.amount', 'request_line.currency_id')
    def _compute_amount_base_total(self):
        for rec in self:
            amount = 0.0
            for line in rec.request_line:
                if line.currency_id != self.env.company.currency_id:
                    amount += line.currency_id._convert(line.amount, self.env.company.currency_id, self.env.company,
                                                        date.today())
                else:
                    amount += line.amount
            rec.amount_base_total = amount
            return amount

    def action_submit(self):
        # if self.employee_id != self.env.user.employee_id:
        #     raise ValidationError('Not Allow to request.Please contact to Administrator.')
        self.write({'state': 'requested'})

    def action_reviewed(self):
        # if self.employee_id != self.env.user.employee_id.parent_id:
        #     raise ValidationError('Not Allow to review.Please contact to Administrator.')
        self.write({'state': 'reviewed'})

    def action_approve(self):
        # if self.employee_id != self.env.user.employee_id.department_id.manager_id:
        #     raise ValidationError('Not Allow to approve.Please contact to Administrator.')
        self.write({'state': 'approved'})

    def action_finance_approve(self):
        if not self.need_level_1_approve and not self.need_level_2_approve:
            self.write({'state': 'final_approve'})
        else:
            self.write({'state': 'finance_approve'})

    def action_cfo_approve(self):
        level1, level2 = self._compute_check_level()
        if self.env.user.id in level1.user_ids.ids:
            if not level2:
                self.write({'state': 'final_approve'})
            else:
                self.write({'state': 'cfo_approve'})
        else:
            raise ValidationError('Not Allow to Approve.Please contact to Administrator.')

    def action_ceo_approve(self):
        level1, level2 = self._compute_check_level()
        if self.env.user.id in level2.user_ids.ids:
            self.write({'state': 'ceo_approve'})
        else:
            raise ValidationError('Not Allow to Approve.Please contact to Administrator.')

    def action_reset_to_draft(self):
        self.write({'state': 'draft'})

    def action_reject(self):
        for rec in self:
            if rec.type == 'supplier' and rec.request_line:
                for line in rec.request_line:
                    if line.payment_id:
                        raise ValidationError(
                            _('Not allowed to Reject. This payment request is already linked to a payment.')
                        )

            have_expense = self.env['hr.expense.sheet'].search([
                ('payment_request_id', '=', rec.id)
            ], limit=1)
            if have_expense:
                if rec.type == 'expense':
                    raise ValidationError(
                        _('Not allowed to Reject. This payment request is already linked to an expense.')
                    )
                elif rec.type == 'advance':
                    raise ValidationError(
                        _('Not allowed to Reject. This payment request is already linked to an advance.')
                    )

            rec.write({'state': 'reject'})

    def action_request_to_cancel(self):
        # Confirmation Msg
        res = self.env['dialog.box.wizard'].open_dialog(
            message='Please Reason?',
            action='self.env["payment.request"].browse(%(val)s).with_context({"rollback": True}).set_to_request_cancel()' % {
                'val': self.id},
            title='Confirm request:',
            mode='cancel_confirm',
            confirm_text=True,
        )
        return res

    def action_cancel_to_request(self):
        self.state = 'cancel'
        self.has_request_to_cancel = False

    def set_to_request_cancel(self):
        reason = self._context.get('name')
        if not reason:
            raise ValidationError('Please Give me Reason.')

        # get to sent approve ids
        to_partner_ids = None
        level1_ids, level2_ids = self._compute_check_level()
        if self.state == 'approved':
            to_partner_ids = self.env.ref('account.group_account_manager').users.partner_id
        elif self.state == 'finance_approve':
            if level1_ids:
                to_partner_ids = level1_ids.user_ids.partner_id
            elif level2_ids:
                to_partner_ids = level2_ids.user_ids.partner_id
        elif self.state == 'cfo_approve':
            if level2_ids:
                to_partner_ids = level2_ids.user_ids.partner_id
        elif self.state == 'ceo_approve':
            to_partner_ids = self.env.ref('account.group_account_manager').users.partner_id
        if not to_partner_ids:
            raise ValidationError('Invalid Cancel Request Confirmation..')

        # Msg Notification
        self.env['mail.message'].create({
            'subject': 'Confirmation to Approve Cancel Request',
            'date': date.today(),
            'author_id': self.env.user.partner_id.id,
            'partner_ids': [(6, 0, to_partner_ids.ids)],
            'body': reason,
            'model': 'payment.request',
            'res_id': self.id,
        })

        # Flag For Cancel Request
        self.has_request_to_cancel = True
        return True

    @api.depends('request_line.po_amount')
    def compute_po_amount_total(self):
        for rec in self:
            rec.po_amount_total = sum(line.po_amount for line in rec.request_line)


class PaymentRequestLine(models.Model):
    _name = "payment.request.line"
    _description = "Payment Reqeust Line"

    name = fields.Char('Description', required=True)
    department_code = fields.Char('Department Code.')
    inv_no = fields.Char('Supplier Bill No.')
    move_ids = fields.Many2many('account.move', 'rel_request_bill', 'request_id', 'invoice_id', string="Bills")
    purchase_ids = fields.Many2many('purchase.order', 'rel_request_purchase', 'request_id', 'purchase_id',
                                    string="Purchase")
    invoice_ids = fields.Many2many('account.move', 'rel_request_invoice', 'request_id', 'invoice_id', string="Invoices")
    filter_move_ids = fields.Many2many('account.move', 'rel_request_invoice_filter', 'request_id', 'invoice_id',
                                       string="Moves Filter", compute='compute_filtered_moves')
    sale_ids = fields.Many2many('sale.order', 'rel_request_sale', 'request_id', 'sale_id', string="Sale Orders")
    po_amount = fields.Float('PO Amount', compute='_compute_po_amount', store=True)
    currency_id = fields.Many2one('res.currency', 'Currency', required=True,
                                  store=True,
                                  related='request_id.currency_id')
    amount = fields.Float('Amount', currency_field='currency_id')
    transit_amount = fields.Float('Transit Amount')
    request_id = fields.Many2one('payment.request', string="Request")
    payment_id = fields.Many2one('account.payment', string="Payment")
    payment_ids = fields.Many2many('account.payment', string="Payments")
    date = fields.Date('Date')
    journal_id = fields.Many2one('account.journal', string="Journal", domain="[('type', 'in', ['cash', 'bank'])]", )
    shipping_note = fields.Char('Remark')
    generated_amount = fields.Float('Generated Amount', compute='_compute_generated_amount', store=True)
    balance = fields.Float('Balance', compute='_compute_balance', store=True)
    payment_ids = fields.Many2many('account.payment', string="Payment(S)", copy=False)
    refund_payment_ids = fields.Many2many('account.payment','rel_refund_payments','request_id', 'ref_payment_id', string="Refund Payment(S)", copy=False)
    ref_move_ids = fields.Many2many('account.move', 'rel_pr_refund_payment', 'request_id', 'move_id', string="Refund (s)", copy=False)
    has_refund = fields.Boolean(compute='compute_has_refund', store=True)

    @api.constrains('move_ids', 'amount')
    def _check_bill_payment_amount(self):
        for line in self:
            for bill in line.move_ids:
                other_lines = self.search([('id', '!=', line.id),('move_ids', 'in', bill.id),])
                previous_amount = sum(
                    other_lines.mapped('amount')
                )
                current_amount = line.amount
                total_amount = previous_amount + current_amount
                if total_amount > bill.amount_total:
                    raise ValidationError(
                        "Payment Request amount exceeds the Bill amount.\n\n"
                        "Bill: %s\n"
                        "Bill Amount: %s\n"
                        "Previous Requested: %s\n"
                        "Current Request: %s\n"
                        "Total Requested: %s"
                        % (
                            bill.name,
                            bill.amount_total,
                            previous_amount,
                            current_amount,
                            total_amount,
                        )
                    )

    def get_refund_payments(self):
        # return self.env['account.payment'].search([('refund_origin_payment_id', 'in', self.payment_ids.ids)])
        return self.refund_payment_ids

    @api.depends('payment_ids', 'payment_ids.contra_move_id', 'payment_ids.contra_move_id.state', 'payment_ids.generate_refund_payment_id')
    def compute_has_refund(self):
        for rec in self:
            has_refund = False
            if rec.get_refund_payments():
                has_refund = True
            rec.has_refund = has_refund


    @api.depends('payment_ids', 'refund_payment_ids')
    def _compute_generated_amount(self):
        for rec in self:
            if rec.refund_payment_ids or rec.request_id.type == 'customer':
                rec.generated_amount = sum(
                    rec.refund_payment_ids.filtered(lambda p: p.state != 'cancel').mapped('amount')) if rec.payment_ids else 0
            else:
                rec.generated_amount = sum(rec.payment_ids.filtered(lambda p: p.state != 'cancel').mapped('amount')) if rec.payment_ids else 0

    @api.depends('generated_amount','amount')
    def _compute_balance(self):
        for rec in self:
            rec.balance = rec.amount - rec.generated_amount


    # ype = fields.Selection([('customer', 'Customer'), ('supplier', 'Supplier'), ('expense', 'Expense'), ('advance', 'Advance')], string='Type', default='supplier')
    @api.constrains('currency_id')
    def _check_currency(self):
        for line in self:
            if line.request_id and line.currency_id != line.request_id.currency_id:
                raise ValidationError(_(
                    "The currency of the line (%s) must match the company currency (%s) of the payment request."
                ) % (line.currency_id.display_name, line.request_id.currency_id.display_name))

    @api.constrains('request_id')
    def _check_parent_state(self):
        for line in self:
            if line.request_id.state in ['approved']:
                raise ValidationError("Cannot add a line when the request is not in Draft state.")

    @api.depends('move_ids.amount_total')
    def _compute_po_amount(self):
        for rec in self:
            rec.po_amount = sum(move.amount_total for move in rec.move_ids if move.amount_total)

    @api.onchange('move_ids', 'purchase_ids', 'invoice_ids', 'sale_ids', 'payment_ids')
    def set_default_amount_onchange(self):
        for rec in self:
            type = rec.request_id.type
            amount = 0.0
            if type in ['supplier']:
                if rec.purchase_ids:
                    amount = sum(rec.purchase_ids.mapped('amount_total'))
                if rec.move_ids:
                    amount = sum(rec.move_ids.mapped('amount_residual'))
            elif type in ['customer']:
                if rec.sale_ids:
                    amount = sum(rec.sale_ids.mapped('amount_total'))
                if rec.invoice_ids:
                    amount = sum(rec.invoice_ids.mapped('amount_residual'))
                if self.payment_ids:
                    # amount = sum(self.payment_ids.mapped('amount'))
                    amount = sum(i.get_entry_balance() for i in self.payment_ids) * -1
            rec.amount = amount
            rec.transit_amount = amount

    @api.constrains('amount', 'move_ids', 'purchase_ids', 'invoice_ids', 'sale_ids')
    def check_valid_amount(self):
        for rec in self:
            result = True
            amount = rec.amount
            type = rec.request_id.type
            if type in ['supplier']:
                if rec.move_ids:
                    if amount > sum(rec.move_ids.mapped('amount_residual')):
                        result = False
                elif rec.purchase_ids:
                    if amount > sum(rec.purchase_ids.mapped('amount_total')):
                        result = False

            elif type in ['customer']:
                if rec.invoice_ids:
                    if amount > sum(rec.invoice_ids.mapped('amount_residual')):
                        result = False
                elif rec.sale_ids:
                    if amount > sum(rec.sale_ids.mapped('amount_total')):
                        result = False
            if not result:
                raise ValidationError('Invalid Amount.')

    @api.depends('sale_ids', 'purchase_ids')
    def compute_filtered_moves(self):
        for rec in self:
            move_ids = []
            if rec.purchase_ids and rec.request_id.generate_type == 'vendor':
                move_ids = rec.purchase_ids.invoice_ids.ids
            if rec.sale_ids and rec.request_id.generate_type == 'customer':
                move_ids = rec.sale_ids.invoice_ids.ids
            rec.filter_move_ids = [(6, 0, move_ids)]

    def unlink(self):
        for record in self:
            if record.request_id.state not in ['draft']:
                raise ValidationError("Can not remove in Final Approve.")
        return super().unlink()

    def action_generate_refund_payment(self):
        if not self.payment_ids:
            raise ValidationError('Nothing Left to Generate Refund.')
        invalid = self.payment_ids.filtered(lambda x: x.contra_move_id.state not in ['draft'] or x.move_id.state not in ['posted'])
        if not self.date:
            raise ValidationError('Please Define Refund Date.')
        if invalid:
            raise ValidationError('Invalid Payment Exist.')
        refund_payments = self.env['account.payment']
        for payment in self.payment_ids:
            if payment.move_id and payment.move_id.state == 'posted':
                refund_payments += payment.with_context(date=self.date).action_contra_refund()

        if len(refund_payments) == 1:
            return {
                'type': 'ir.actions.act_window',
                'name': _('Payment'),
                'res_model': 'account.payment',
                'res_id': refund_payments.id,
                'view_mode': 'form',
                'target': 'current',
            }
        else:
            return {
                "type": "ir.actions.act_window",
                "res_model": "account.payment",
                "domain": [('id', 'in', refund_payments.ids)],
                "name": _("Refund Payments"),
                'view_mode': 'list,form',
            }

    def create_payment(self, amount, journal,payment_term, date, exchange_rate=1):
        for rec in self:
            if not rec.request_id.partner_id.property_account_current_liabilities_id or not rec.request_id.partner_id.property_account_current_asset_id:
                raise ValidationError('Please Define Current Asset or Liabilities Account on Partner.')
            if not rec.request_id.company_id.contra_journal_id:
                raise ValidationError("Please Define Contra Journal")
            payment_type = 'inbound' if rec.request_id.type == 'customer' and rec.request_id.sub_type != 'deposit' else 'outbound'
            partner_type = 'customer' if rec.request_id.type == 'customer' else 'supplier'
            vals = {
                'partner_id': rec.request_id.partner_id.id,
                'date': date,
                'journal_id': journal.id,
                'amount': amount,
                'currency_id': rec.currency_id.id,
                'memo': rec.name,
                'payment_type': payment_type,
                'payment_term': payment_term,
                'partner_type': partner_type,
                'payment_request_ids': [(6, 0, rec.request_id.ids)],
                'res_branch_id': rec.request_id.branch_id.id,
                'analytic_distribution': rec.request_id.analytic_distribution,
                'exchange_rate': exchange_rate,
            }
            payment_id = self.env['account.payment'].create(vals)
            payment_id.action_post()
            rec.journal_id = journal.id
            rec.date = date
            if rec.request_id.type == 'supplier' or (rec.request_id.sub_type != 'deposit' and rec.request_id.generate_type == 'customer'):
                rec.payment_ids = [(4, payment_id.id)]
            else:
                self.reconcile_refund_payment(payment_id)


    def reconcile_refund_payment(self, payment_id):
        to_reconcile = self.env['account.move.line']
        for payment in self.payment_ids.sorted(key=lambda l: abs(l.pr_balance)):
            to_reconcile = self.env['account.move.line']
            to_reconcile += payment.move_id.line_ids.filtered(
                lambda x: x.amount_residual != 0.0 and x.account_id.reconcile)
            if payment.contra_move_id and payment.contra_move_id.state == 'posted':
                to_reconcile += payment.contra_move_id.line_ids.filtered(
                    lambda x: x.amount_residual != 0.0 and x.account_id.reconcile)
                if payment_id.contra_move_id and payment_id.contra_move_id.state == 'draft':
                    payment_id.contra_move_id.action_post()
            if payment_id.state == 'paid':
                to_reconcile += payment_id.move_id.line_ids.filtered(
                    lambda x: x.amount_residual != 0.0 and x.account_id.reconcile)
                if payment_id.contra_move_id and payment_id.contra_move_id.state == 'posted':
                    to_reconcile += payment_id.contra_move_id.line_ids.filtered(
                        lambda x: x.amount_residual != 0.0 and x.account_id.reconcile)

            if not to_reconcile:
                continue

            to_reconcile = to_reconcile.sorted(key=lambda l: abs(l.amount_residual))
            for account in to_reconcile.mapped('account_id'):
                lines = to_reconcile.filtered(lambda l: l.account_id == account)

                if len(lines) < 2:
                    continue

                # optional: debit/credit နှစ်ဖက်လုံးရှိမှ reconcile
                if not any(lines.mapped('debit')) or not any(lines.mapped('credit')):
                    continue

                lines.reconcile()
        if to_reconcile:
            self.refund_payment_ids = [(4, payment_id.id)]


    def action_generate_line_payment(self):
        self.ensure_one()
        return {
            'name': _('Payment'),
            'type': 'ir.actions.act_window',
            'res_model': 'payment.request.line.wizard',
            'view_mode': 'form',
            'target': 'new',
            'domain': [
            ],
            'context': {
                'default_payment_request_line_id': self.id,
                'default_amount_to_generate': self.balance,
                'default_journal_id': self.journal_id.id,
                'default_date': self.date,
            },
        }



