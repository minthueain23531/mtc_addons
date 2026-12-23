from odoo import models, fields, api, _
from odoo.exceptions import ValidationError, UserError, AccessError
from datetime import date, datetime,timedelta
from odoo.addons.dynamic_sequence_by_model.dynamic_sequence_by_model import get_dynamic_sequence

"""
    Model: Purchase Request
    Description: Represents a purchase request that contains supplier details, trade terms, shipment information,
    currency, request lines, remarks, and terms and conditions."""


class PurchaseRequest(models.Model):
    _name = 'purchase.request'
    _inherit = ['mail.thread','report.helper.mixin', 'mail.activity.mixin']
    _description = 'Purchase Request'

    def _approver_1_ids_domain(self):
        return [('id', 'in', self.env.company.approver_1_ids.ids)]

    def _approver_2_ids_domain(self):
        return [('id', 'in', self.env.company.approver_2_ids.ids)]

    def _approver_3_ids_domain(self):
        return [('id', 'in', self.env.company.approver_3_ids.ids)]

    name = fields.Char(string='Name')
    date = fields.Datetime(string='Date', default=lambda self: datetime.now())
    schedule_date = fields.Datetime(
        string='Schedule Date',
        tracking=True,
    )
    reference_no = fields.Char(string="Reference No.")
    partner_id = fields.Many2one('res.partner', string="Supplier Name")
    company_id = fields.Many2one('res.company', string='Company', index=True, default=lambda self: self.env.company)
    supplier_mill_name = fields.Char(string="Mill", related='partner_id.supplier_mill_name')
    country_origin = fields.Many2one('res.country', string="Country Origin", related='partner_id.country_id')
    # trade_term = fields.Char(string="Trade term")
    payment_term_id = fields.Many2one(
        comodel_name='account.payment.term', string='Trade Term')
    shipment_date = fields.Datetime(string='Shipment Date')
    currency_id = fields.Many2one('res.currency', 'Currency')
    request_line_ids = fields.One2many('purchase.request.line', 'request_id', string='Request Lines', store=True,
                                       )
    remark = fields.Char(string="Internal Note", translate=False)
    notes = fields.Html('Terms and Conditions', copy=False)
    note = fields.Text('Note.', tracking=True)
    grand_total = fields.Monetary(string='Grand Total', compute='_compute_grand_total', store=True,
                                  currency_field='currency_id')
    approver_1_ids = fields.Many2many('hr.employee', 'rel_pr_approver_1', 'employee_id', 'approver_id',
                                      string="Approver I", domain=_approver_1_ids_domain, required=False,
                                      default=lambda self: self.env.company.approver_1_ids)
    approver_2_ids = fields.Many2many('hr.employee', 'rel_pr_approver_2', 'employee_id', 'approver_id',
                                      string="Approver II", domain=_approver_2_ids_domain, required=False,
                                      default=lambda self: self.env.company.approver_2_ids)
    approver_3_ids = fields.Many2many('hr.employee', 'rel_pr_approver_3', 'employee_id', 'approver_id',
                                      string="Approver III", domain=_approver_3_ids_domain, required=False,
                                      default=lambda self: self.env.company.approver_3_ids)
    state = fields.Selection([('draft', 'Draft'),
                              ('submit', 'Submit'),
                              ("reject", "Rejected"),
                              ('approve_1', 'Approve By Approver 1'),
                              ('approve_2', 'Approve By Approver 2'),
                              ('approve_3', 'Approve By Approver 3'),
                              ('final_approve', 'Final Approved'),
                              ('manual_close', 'Manual Closed'), ],
                             string='Status', default='draft', copy=False, index=True, readonly=True, store=True,
                             tracking=True)
    # location_dest_id = fields.Many2one('stock.location', string="Destination Location",
    #                                    domain="[('usage', '=', 'internal')]",
    #                                    default=lambda self: self.env.user.property_warehouse_id.lot_stock_id)

    trade_term_id = fields.Many2one('trade.term', string="Trade Term")
    date_approve = fields.Datetime('Confirmation Date', readonly=True)
    reason = fields.Char('Reason')
    picked = fields.Boolean(string="Picked", default=False)

    def action_approve(self):
        self.write({'state': 'final_approve'})
        self.write({'date_approve': fields.Datetime.now()})

    def action_submit(self):
        self.write({'state': 'submit'})

    def action_reject(self):
        self.write({"state": "reject"})

    def action_manual_close(self):
        for pr in self:
            # Search if this PR is used in any Purchase Agreement
            linked_pa = self.env['purchase.requisition'].search([
                ('purchase_request_ids', 'in', pr.id)
            ], limit=1)
            if linked_pa:
                raise UserError(_("This Purchase Request is used in a Purchase Agreement and cannot be closed."))
        name = self.env.context.get('name')
        if name:
            self.reason = name
        self.write({'state': 'manual_close' })
    def action_manual_close_wizard(self):
        # Confirmation Msg
        res = self.env['dialog.box.wizard'].open_dialog(
            message='Are You Sure to Close?',
            action='self.env["purchase.request"].browse(%(val)s).with_context({"rollback": True,"name": "%(name)s"}).action_manual_close()' % {
                'val': self.id,
                'name': self.name},
            title='Confirm request:',
            mode='cancel_confirm',
            confirm_text=True,
        )
        return res

    @api.constrains("request_line_ids", "state")
    def check_line_exist(self):
        for rec in self:
            if not rec.request_line_ids:
                raise ValidationError("Empty Request Line.")

    def action_approve_1(self):
        if self.env.user.employee_id.id not in self.approver_1_ids.ids:
            raise ValidationError('You are not allow to approve. Please contact to Administrator')
        self.write({'state': 'approve_1'})

    def action_approve_2(self):
        if self.env.user.employee_id.id not in self.approver_2_ids.ids:
            raise ValidationError('You are not allow to approve. Please contact to Administrator')
        self.write({'state': 'approve_2'})

    def action_approve_3(self):
        for record in self:
            if self.env.user.employee_id.id not in record.approver_3_ids.ids:
                raise ValidationError('You are not allowed to approve. Please contact the Administrator')
            record.write({
                'state': 'approve_3',
                'date_approve': fields.Datetime.now()
            })

    @api.model_create_multi
    def create(self, vals_list):
        """
        Multi-record safe creation.
        Set name using dynamic sequence and ensure order_type is provided.
        """
        for vals in vals_list:
            if not vals.get('order_type'):
                raise UserError('Order type must be specified....')
            order_type = self.env['order.type'].browse(vals.get('order_type'))
            short_code = order_type.short_code if order_type.use_short_code else ''
            vals['name'] = get_dynamic_sequence(self, 'PR', short_code) or _('New')
        return super(PurchaseRequest, self).create(vals_list)

    @api.depends('request_line_ids.amount')
    def _compute_grand_total(self):
        """Compute the grand total amount based on the amounts in request lines."""
        for record in self:
            record.grand_total = sum(line.amount for line in record.request_line_ids)

    def unlink(self):
        raise AccessError("You are not allowed to delete records of this model.")

    def get_print_time(self):
        utc_now = datetime.utcnow()
        real_time = utc_now + timedelta(hours=6, minutes=30)
        return real_time.strftime("%H:%M:%S")


class PurchaseRequestLine(models.Model):
    _name = 'purchase.request.line'
    _description = 'Purchase Request Line'

    no = fields.Integer(string='No.', compute='_compute_no', store=True)
    product_code = fields.Char(string="Stock Code", store=True)
    product_id = fields.Many2one('product.product', string="Stock Name", domain="[('is_storable', '=', True)]", )
    description = fields.Char(string='Description')
    remark = fields.Char(string="Remark")
    unit = fields.Many2one('uom.uom', string="Unit", domain="[('category_id', '=', product_uom_category_id)]")
    product_uom_category_id = fields.Many2one(related='product_id.uom_id.category_id')
    qty = fields.Float(string='Qty', digits='Product Unit of Measure')
    unit_price = fields.Float(string='Unit Price')
    amount = fields.Float(string="Amount", compute='_compute_amount', store=True)
    request_id = fields.Many2one('purchase.request', string='Purchase Request', index=True, required=True,
                                 ondelete='cascade')
    location_dest_id = fields.Many2one('stock.location', string="Destination Location",
                                       domain="[('usage', '=', 'internal')]",
                                       default=lambda self: self.env.user.property_warehouse_id.lot_stock_id)
    grand_total = fields.Float(string='Grand Total')
    on_hand_qty = fields.Float(string='On Hand Qty', store=True, digits="Product Unit of Measure")
    base_uom = fields.Char('Base UOM', store=True)

    @api.depends('request_id.request_line_ids')
    def _compute_no(self):
        for line in self:
            lines = line.request_id.request_line_ids
            line.no = list(lines).index(line) + 1 if line in lines else 0

    @api.depends('qty', 'unit_price')
    def _compute_amount(self):
        """Compute the total amount for each line based on quantity and unit price."""
        for line in self:
            line.amount = line.qty * line.unit_price

    # @api.depends('product_id')
    # def _compute_on_hand_qty(self):
    #     """Compute the on-hand quantity based on the selected product."""
    #     for line in self:
    #         if line.product_id:
    #             # Fetch the on-hand quantity from stock
    #             line.on_hand_qty = line.product_id.qty_available
    #         else:
    #             line.on_hand_qty = 0.0
    @api.onchange('product_id', 'location_dest_id')
    def _onchange_product_id(self):
        """Set on-hand quantity for the selected location."""
        if self.product_id and self.location_dest_id:
            product = self.product_id.with_context(
                location=self.location_dest_id.id
            )
            self.on_hand_qty = product.qty_available
        else:
            self.on_hand_qty = 0.0

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            product_id = vals.get('product_id')
            location_id = vals.get('location_dest_id')

            if product_id:
                product = self.env['product.product'].browse(product_id)

                if location_id:
                    product = product.with_context(location=location_id)

                vals['on_hand_qty'] = product.qty_available

        return super().create(vals_list)