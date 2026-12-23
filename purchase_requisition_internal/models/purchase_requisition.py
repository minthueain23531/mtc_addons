from odoo import fields, models, api
from odoo.exceptions import AccessError
from odoo.exceptions import ValidationError
from collections import defaultdict
from odoo.tools.float_utils import float_repr

class PurchaseRequisition(models.Model):
    _inherit = 'purchase.requisition'
    _description = "Purchase Requisition"

    vendor_id = fields.Many2one('res.partner', string='Vendor', check_company=True,
                                domain="[('state', 'in', ('draft', 'validated', 'approved')), ('supplier_rank', '>', 0)]"
                                )
    request_customer_count = fields.Integer(compute="_compute_request_customer_ids")
    approve_partner = fields.Boolean(compute="_compute_is_approve_partner", store=False)
    purchase_inquiry_ids = fields.Many2many('purchase.inquiry', string='Purchase Inquiry')
    is_vendor = fields.Boolean(compute='_compute_is_vendor', store=False)
    trade_term_id = fields.Many2one('trade.term', string='Trade Terms')
    mill = fields.Char(string='Mill')
    country_id = fields.Many2one(comodel_name='res.country', string='Country Origin')
    reason = fields.Char('Reason')
    documents_need = fields.Char('Documents Need')
    cost_saving = fields.Char('Cost Saving')
    saving = fields.Char('Savings %')
    purpose = fields.Char('Purpose')
    total_qty_by_uom = fields.Text(
        string="Doc Qty (total)",
        compute="_compute_total_qty_by_uom",
        readonly=True,
        store=False,
    )
    total_qty_by_base = fields.Text(
        string="Base Qty (total)",
        compute="_compute_total_qty_by_base",
        readonly=True,
        store=False,
    )

    @api.depends("line_ids.product_qty", "line_ids.product_uom_id")
    def _compute_total_qty_by_uom(self):
        """
        Compute total quantities grouped by DOC UOM across all lines.
        """
        for record in self:
            totals = defaultdict(float)
            for line in record.line_ids:
                if line.product_uom_id:
                    totals[line.product_uom_id.display_name] += line.product_qty
            precision = self.env['decimal.precision'].precision_get(
                'Product Unit of Measure'
            )
            # Prepare a nice string to display
            record.total_qty_by_uom = ", ".join(
                [
                    f"{float_repr(product_qty, precision)} {product_uom_id}"
                    for product_uom_id, product_qty in totals.items()
                ]
            )

    @api.depends("line_ids.base_qty", "line_ids.base_uom_name")
    def _compute_total_qty_by_base(self):
        for record in self:
            totals = defaultdict(float)
            for line in record.line_ids:
                if line.base_uom_name:
                    totals[line.base_uom_name] += line.base_qty

            precision = self.env['decimal.precision'].precision_get(
                'Product Unit of Measure'
            )

            record.total_qty_by_base = ", ".join(
                [
                    f"{float_repr(base_qty, precision)} {base_uom}"
                    for base_uom, base_qty in totals.items()
                ]
            )

    @api.constrains('line_ids', 'purchase_request_ids')
    def check_not_one_line(self):
        if not self.line_ids:
            raise ValidationError('Please Add at least one line.')

    @api.onchange('vendor_id')
    def _onchange_vendor(self):
        # Overridden to remove original warning logic
        pass

    def unlink(self):
        if not self.env.user.has_group('base.group_system'):
            raise AccessError("Only administrators can delete records.")
        return super(PurchaseRequisition, self).unlink()


    def action_cancel(self):
        name = self.env.context.get('name')
        if name:
            self.reason = name
        self.write({'state': 'cancel'})

    def action_done(self):
        res = super().action_done()
        name = self.env.context.get('name')
        if name:
            self.write({'reason': name})
        return res

    def action_cancel_wizard(self):
        # Confirmation Msg
        res = self.env['dialog.box.wizard'].open_dialog(
            message='Are You Sure to Cancel?',
            action='self.env["purchase.requisition"].browse(%(val)s).with_context({"rollback": True,"name": "%(name)s"}).action_cancel()' % {
                'val': self.id,
                'name': self.name},
            title='Confirm request:',
            mode='cancel_confirm',
            confirm_text=True,
        )
        return res

    def action_manual_close_wizard(self):
        # Confirmation Msg
        res = self.env['dialog.box.wizard'].open_dialog(
            message='Are You Sure to Close?',
            action='self.env["purchase.requisition"].browse(%(val)s).with_context({"rollback": True,"name": "%(name)s"}).action_done()' % {
                'val': self.id,
                'name': self.name},
            title='Confirm request:',
            mode='cancel_confirm',
            confirm_text=True,
        )
        return res

    @api.depends('vendor_id')
    def _compute_is_vendor(self):
        for rec in self:
            if rec.vendor_id:
                existing = self.search([
                    ('vendor_id', '=', rec.vendor_id.id),
                    ('id', '!=', rec.id)
                ], limit=1)
                rec.is_vendor = bool(existing)
            else:
                rec.is_vendor = False

    @api.onchange('purchase_inquiry_ids')
    def onchange_purchase_inquiry_ids(self):
        self.line_ids = False
        line_vals = []
        if self.purchase_inquiry_ids:
            for inquiry in self.purchase_inquiry_ids:
                for line in inquiry.line_ids:
                    if line.product_id:
                        line_vals.append((0, 0, {
                            'product_id': line.product_id.id,
                            'product_qty': line.qty,
                            'product_description_variants': line.product_description,
                            'product_uom_id': (
                                line.product_uom_id.id
                                if hasattr(line, 'product_uom_id') and line.product_uom_id
                                else line.product_id.uom_id.id
                            ),
                            'price_unit': line.unit_price,
                            'purchase_inquiry_id': inquiry.id,
                        }))

            if line_vals:
                self.line_ids = line_vals

    @api.depends('vendor_id')
    def _compute_is_approve_partner(self):
        for rec in self:
            rec.approve_partner = True if rec.vendor_id.state == 'approved' else False

    def _compute_request_customer_ids(self):
        for record in self:
            record.request_customer_count = self.env['customer.approval.request'].search_count(
                [('partner_id', '=', record.vendor_id.id)])

    def action_request_customer_approval(self):
        """ Opens the Customer Approval Request form with pre-filled customer """
        return {
            'type': 'ir.actions.act_window',
            'name': 'Customer Approval Request',
            'res_model': 'customer.approval.request',
            'view_mode': 'form',
            'view_type': 'form',
            'target': 'current',
            'context': {
                'default_partner_id': self.vendor_id.id,
            }
        }

    def action_open_request_customer(self):
        """ Opens the Customer Approval Request form from sale quotation with button box """
        return {
            "name": f"{self.display_name} Approval Request Customer",
            "type": "ir.actions.act_window",
            "res_model": "customer.approval.request",
            "view_mode": "form",
            'context': {
                'default_partner_id': self.vendor_id.id,
            }
        }

#     for report py3o
    def get_contact_person(self):
        for record in self:
            if record.vendor_id:
                contacts = record.vendor_id.child_ids
                if contacts:
                    contact_person = ", ".join(contacts.mapped("name"))
                else:
                    contact_person = ''
                return contact_person

