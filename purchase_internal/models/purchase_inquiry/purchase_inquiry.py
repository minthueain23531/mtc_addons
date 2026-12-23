from odoo import models, fields, api, _, Command
from odoo.exceptions import UserError, AccessError
from datetime import datetime

"""
    Model: Purchase Inquiry
    Description: Represents a purchase inquiry that contains products to purchase
    and terms and conditions."""


class PurchaseInquiry(models.Model):
    _name = 'purchase.inquiry'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _description = 'Purchase Inquiry'

    name = fields.Char(string='Inquiry', tracking=True, copy=False, readonly=True)
    date = fields.Date(string='Date', required=True)
    line_ids = fields.One2many('purchase.inquiry.line', 'inquiry_id', string='Inquiry Lines', copy=True)
    state = fields.Selection(
        selection=[
            ('draft', 'Draft'),
            ('confirmed', 'Confirmed'),
            ('done', 'Closed'),
            ('cancel', 'Cancelled')
        ],
        string='Status', tracking=True, required=True,
        copy=False, default='draft')
    description = fields.Html()
    active = fields.Boolean('Active', default=True)
    company_id = fields.Many2one('res.company', string='Company', index=True, default=lambda self: self.env.company)
    purchase_request_id = fields.Many2one('purchase.request', string="Purchase Request",
                                          domain="[('state', 'in', ['approve_3', 'final_approve'])]", copy=False)
    quantity_tolerance = fields.Char(string='Quantity Tolerance')
    weight_tolerance = fields.Char(string='Weight Tolerance')
    trade_term_id = fields.Many2one('trade.term', string='Trade Terms')
    payment_term_id = fields.Many2one(comodel_name='account.payment.term', string='Payment Term')
    invoice_method_id = fields.Many2one(comodel_name='invoice.method', string='Invoice Method')
    shipment_date = fields.Date(string='Shipment Date')
    mill = fields.Char(string='Mill')
    country_id = fields.Many2one(comodel_name='res.country', string='Country Origin')
    location_id = fields.Char(string='Port of Location')
    standard = fields.Char(string='Standard')
    date_start = fields.Date(string='Start Date', tracking=True)
    date_end = fields.Date(string='End Date', tracking=True)
    order_type_id = fields.Many2one('order.type', string="Order Type")

    @api.onchange('purchase_request_id')
    def _onchange_purchase_request_id(self):
        self.line_ids = None
        self.write({
            'shipment_date': self.purchase_request_id.shipment_date if self.purchase_request_id else None,
            'trade_term_id': self.purchase_request_id.trade_term_id.id if self.purchase_request_id else None,
            'order_type_id': self.purchase_request_id.order_type.id if self.purchase_request_id else None,
            'line_ids': [Command.create({
                'product_code': pr_line.product_code,
                'product_id': pr_line.product_id.id,
                'product_description': pr_line.description,
                'product_uom_id': pr_line.unit,
                'qty': pr_line.qty,
                'unit_price': pr_line.unit_price,
                'amount': pr_line.amount,
            }) for pr_line in self.purchase_request_id.request_line_ids]
        })

    @api.model_create_multi
    def create(self, vals_list):
        """
        Multi-record safe creation.
        - Validates 'order_type_id'
        - Generates custom name: IQ<short_code><YYYYMMDD>-<sequence>
        """
        for vals in vals_list:
            if not vals.get('order_type_id'):
                raise UserError('Order type must be specified')

            order_type = self.env['order.type'].browse(vals.get('order_type_id'))
            short_code = order_type.short_code if order_type.use_short_code else ''

            if not vals.get('name'):
                today = datetime.today().strftime('%Y%m%d')
                last_record = self.search([
                    ('name', 'ilike', today),
                    ('order_type_id', '=', vals.get('order_type_id'))
                ], order='name desc', limit=1)

                if last_record and last_record.name:
                    try:
                        last_number = int(last_record.name.split('-')[-1])
                        new_number = str(last_number + 1).zfill(2)
                    except (IndexError, ValueError):
                        new_number = '01'
                else:
                    new_number = '01'

                vals['name'] = f"IQ{short_code}{today}-{new_number}"

        return super(PurchaseInquiry, self).create(vals_list)

    def unlink(self):
        # Draft requisitions could have some requisition lines.
        # self.line_ids.unlink()
        raise AccessError("You are not allowed to delete records of this model.")
        # return super().unlink()

    def action_cancel(self):
        # try to set all associated quotations to cancel state
        #     requisition.purchase_ids.button_cancel()
        #     for po in requisition.purchase_ids:
        #         po.message_post(body=_('Cancelled by the agreement associated to this quotation.'))
        self.state = 'cancel'

    def action_manual_close_wizard(self):
        # Confirmation Msg
        res = self.env['dialog.box.wizard'].open_dialog(
            message='Are You Sure to Close?',
            action='self.env["purchase.inquiry"].browse(%(val)s).with_context({"rollback": True}).action_done()' % {
                'val': self.id},
            title='Confirm request:',
            mode='cancel_confirm',
            confirm_text=True,
        )
        return res

    def action_cancel_wizard(self):
        # Confirmation Msg
        res = self.env['dialog.box.wizard'].open_dialog(
            message='Are You Sure to Cancel?',
            action='self.env["purchase.inquiry"].browse(%(val)s).with_context({"rollback": True}).action_cancel()' % {
                'val': self.id},
            title='Confirm request:',
            mode='cancel_confirm',
            confirm_text=True,
        )
        return res

    def action_confirm(self):
        self.ensure_one()
        if not self.line_ids:
            raise UserError(_("You cannot confirm inquiry '%(inquiry)s' because it does not contain any product lines.",
                              inquiry=self.name))
        for inquiry_line in self.line_ids:
            # if inquiry_line.unit_price <= 0.0:
            #     raise UserError(_('You cannot confirm a inquiry with lines missing a price.'))
            if inquiry_line.qty <= 0.0:
                raise UserError(_('You cannot confirm a inquiry with lines missing a quantity.'))
        self.state = 'confirmed'

    def action_draft(self):
        self.ensure_one()
        self.state = 'draft'

    def action_done(self):
        """
        Generate all purchase order based on selected lines, should only be called on one inquiry at a time
        """
        # if any(purchase_order.state in ['draft', 'sent', 'to approve'] for purchase_order in self.mapped('purchase_ids')):
        #     raise UserError(_("To close this purchase requisition, cancel related Requests for Quotation.\n\n"
        #         "Imagine the mess if someone confirms these duplicates: double the order, double the trouble :)"))

        self.write({'state': 'done'})

    @api.ondelete(at_uninstall=False)
    def _unlink_if_draft_or_cancel(self):
        if any(inquiry.state not in ('draft', 'cancel') for inquiry in self):
            raise UserError(_('You can only delete draft or cancelled inquiries.'))


class PurchaseInquiryLine(models.Model):
    _name = 'purchase.inquiry.line'
    _description = 'Purchase Inquiry Line'

    product_id = fields.Many2one('product.product', string='Stock Name', domain=[('purchase_ok', '=', True)])
    product_code = fields.Char(string="Stock Code", store=True)
    product_grade = fields.Many2one('product.grade', string='Grade', related="product_id.product_grade")
    coating_id = fields.Many2one('product.coating', string='Coating', related="product_id.coating_id")
    brand_id = fields.Many2one('product.brand', string="Brand", related="product_id.brand_id")
    model_id = fields.Many2one('product.model', string='Model', related="product_id.model_id")
    product_description = fields.Char('Description')
    specification = fields.Char(string='Detail Specification', related="product_id.product_tmpl_id.specification")
    ft_ton = fields.Float(string="Ft/Ton")
    product_uom_id = fields.Many2one('uom.uom', string="Unit", domain="[('category_id', '=', product_uom_category_id)]")
    product_uom_category_id = fields.Many2one(related='product_id.uom_id.category_id')
    color_id = fields.Many2one(related='product_id.product_tmpl_id.product_color')
    qty = fields.Float(string='Qty')
    unit_price = fields.Float(string='Unit Price')
    amount = fields.Float(string="Amount", compute='_compute_amount', store=True)
    inquiry_id = fields.Many2one('purchase.inquiry', string='Purchase Inquiry ID', index=True, required=True,
                                 ondelete='cascade')

    # company_id = fields.Many2one('res.company', related='inquiry_id.company_id', string='Company', store=True, readonly=True)

    @api.depends('qty', 'unit_price')
    def _compute_amount(self):
        """Compute the total amount for each line based on quantity and unit price."""
        for line in self:
            line.amount = line.qty * line.unit_price

    @api.depends('product_id')
    def _compute_product_uom_id(self):
        for line in self:
            line.product_uom_id = line.product_id.uom_ids
