from odoo import models, fields, api, _
from odoo.exceptions import ValidationError, UserError, AccessError
from datetime import date, datetime, timedelta
from odoo.addons.dynamic_sequence_by_model.dynamic_sequence_by_model import (
    get_dynamic_sequence,
)
from odoo.addons.report_xlsx_helper.models.report_helper import ReportHelperMixin
from bs4 import BeautifulSoup

class SaleOrder(models.Model,ReportHelperMixin):
    _inherit = "sale.order"
    _description = "Sale Order"

    cancel_reason_id = fields.Many2one('sale.order.reason', string="Cancel Reason", copy=False, tracking=True)
    close_reason_id = fields.Many2one('sale.order.reason', string="Close Reason", copy=False, tracking=True)

    def _open_reason_dialog(self, operation):
        self.ensure_one()
        label = _("cancel") if operation == "cancel" else _("close")
        action = (
            "self.env['sale.order'].browse(%d).with_context"
            "({'reason_operation': '%s'}).action_set_reason()"
        ) % (self.id, operation)
        return self.with_context(reason_operation=operation).env['dialog.box.wizard'].open_dialog(
            _("Please enter a reason to %s this sales order.") % label,
            action, _("Sales Order Reason"), confirm_text=True,
        )

    def action_cancel(self):
        self.ensure_one()
        return self._open_reason_dialog('cancel')

    def action_lock(self):
        self.ensure_one()
        return self._open_reason_dialog('close')

    def action_set_reason(self):
        self.ensure_one()
        operation = self.env.context.get('reason_operation')
        reason = self.env['sale.order.reason'].browse(self.env.context.get('reason_id')).exists()
        if not reason or reason.reason_type != operation or not reason.active:
            raise UserError(_("Select a valid reason from the configured master data."))
        if operation == 'cancel':
            self.write({'cancel_reason_id': reason.id})
            return super().action_cancel()
        if operation == 'close':
            self.write({'close_reason_id': reason.id})
            return self.with_context(skip_close_reason=True).action_close()
        raise UserError(_("Invalid reason operation."))
    # These fields are created for sale order view

    order_type = fields.Many2one(
        'order.type',
        string='Order Type',
        required=True,
        tracking=True
    )
    employee_id = fields.Many2one('hr.employee', string="Sale Person")
    department_id = fields.Many2one(
        "hr.department", string="Department", related="employee_id.department_id"
    )
    car_number = fields.Many2one('car.number', string="Car Number")
    car_no = fields.Char(string="Car No")
    customer_type = fields.Many2one(
        'res.partner.type',
        string="Customer Type",
        related='partner_id.partner_type_id',
    )
    industry_ids = fields.Many2many(
        'res.partner.industry',
        string="Industry",
        related='partner_id.new_industry_id',
        readonly=False
    )

    sale_channel_id = fields.Many2one('sale.channel', string="Sale Channel")
    payment_method = fields.Selection([("cash", "Cash"),
                                     ("credit", "Credit")], string='Payment Method', compute='compute_term_values', store=True)
    price_term = fields.Char(string='Price Term')
    weighing = fields.Char(string='Weighing')
    term_locations = fields.Char(string="Stock Location", compute='compute_term_locations', store=True)
    term_delivery = fields.Char('Term Delivery')

    loading_at = fields.Char(string="Loading at")
    unloading_at = fields.Char(string="Unloading to")
    tc_info = fields.Char(string="TC")
    other_service = fields.Char(string="Other Service")
    contact_info = fields.Char(string="Contact Info")
    truck_info = fields.Char(string="Truck Info")
    sales_types_id = fields.Many2one('sales.types', string='Sales Types')
    delivery_address = fields.Char(string="Address", related='partner_id.contact_address_complete')
    order_confirm_date = fields.Date(string='Order Confirm Date')
    backup_data_ref = fields.Char(string="Back Data Ref", tracking=True)
    note_text = fields.Text(string="Terms and Conditions",store=True,tracking=True)

    @api.depends('order_line')
    def compute_term_locations(self):
        for rec in self:
            rec.term_locations = ''


    @api.depends('payment_term_id')
    def compute_term_values(self):
        for rec in self:
            payment_method = 'credit'
            if rec.payment_term_id:
                if rec.payment_term_id.name == 'Immediate Payment':
                    payment_method = 'cash'
            rec.payment_method = payment_method


    # team_channel_ids = fields.Many2many(
    #     'sale.channel',
    #     compute='_compute_team_channel_ids',
    #     string="Team Channels"
    # )

    # @api.depends('team_id')
    # def _compute_team_channel_ids(self):
    #     for order in self:
    #         if order.team_id:
    #             order.team_channel_ids = order.team_id.sales_channel_ids
    #         else:
    #             order.team_channel_ids = [(5,)]
    #
    @api.onchange('team_id')
    def _onchange_sale_team_id_set_pricelist(self):
        for order in self:
            if order.team_id and order.team_id.pricelist_id:
                order.pricelist_id = order.team_id.pricelist_id

    # def _prepare_invoice(self):
    #     """Prepare the dict of values to create the new invoice for a purchase order."""
    #     res = super(SaleOrder, self)._prepare_invoice()
    #     self.ensure_one()
    #     delivery_note = False
    #     if self.selected_picking_ids:
    #         notes = []
    #         for picking in self.selected_picking_ids:
    #             if picking.note_html_to_text:
    #                 text = BeautifulSoup(picking.note_html_to_text, "html.parser").get_text(" ", strip=True)
    #                 notes.append(text)
    #         if notes:
    #             delivery_note = ",".join(notes)
    #     res.update({
    #         'order_type_id': self.order_type.id,
    #         'loading_at': self.loading_at,
    #         'unloading_at': self.unloading_at,
    #         'tc_info': self.tc_info,
    #         'other_service': self.other_service,
    #         'contact_info': self.contact_info,
    #         'truck_info': self.truck_info,
    #         'delivery_date': self.commitment_date,
    #         'sales_types_id': self.sales_types_id.id,
    #         'delivery_address': self.delivery_address,
    #         'industry_ids': self.industry_ids.ids,
    #         'employee_id': self.employee_id.id,
    #         'narration_text': delivery_note or False,
    #     })
    #     return res

    def _prepare_invoice(self):
        """Prepare the dict of values to create the new invoice for a purchase order."""
        res = super(SaleOrder, self)._prepare_invoice()
        self.ensure_one()
        delivery_note = False
        loading_at = self.loading_at
        unloading_at = self.unloading_at
        tc_info = self.tc_info
        other_service = self.other_service
        contact_info = self.contact_info
        truck_info = self.truck_info

        if self.selected_picking_ids:
            notes = []
            for picking in self.selected_picking_ids:
                if picking.loading_at:
                    loading_at = picking.loading_at

                if picking.unloading_at:
                    unloading_at = picking.unloading_at

                if picking.tc_info:
                    tc_info = picking.tc_info

                if picking.other_service:
                    other_service = picking.other_service

                if picking.contact_info:
                    contact_info = picking.contact_info

                if picking.truck_info:
                    truck_info = picking.truck_info

                # Delivery note
                if picking.note_html_to_text:
                    text = BeautifulSoup(picking.note_html_to_text, "html.parser").get_text(" ", strip=True)
                    notes.append(text)
            if notes:
                delivery_note = ",".join(notes)
        res.update({
            'order_type_id': self.order_type.id,
            'loading_at': loading_at,
            'unloading_at': unloading_at,
            'tc_info': tc_info,
            'other_service': other_service,
            'contact_info': contact_info,
            'truck_info': truck_info,
            'delivery_date': self.commitment_date,
            'sales_types_id': self.sales_types_id.id,
            'delivery_address': self.delivery_address,
            'industry_ids': self.industry_ids.ids,
            'employee_id': self.employee_id.id,
            'narration_text': delivery_note or False,
        })
        return res

    def _prepare_picking(self):
        vals = super(SaleOrder, self)._prepare_picking()

        vals.update({
            'loading_at': self.loading_at,
            'unloading_at': self.unloading_at,
            'tc_info': self.tc_info,
            'other_service': self.other_service,
            'contact_info': self.contact_info,
            'truck_info': self.truck_info,
        })

        return vals

    @api.model_create_multi
    def create(self, vals_list):
        """Assign dynamic sequence for each sale order based on tax_type and parent_sale_order_id"""
        for vals in vals_list:
            short_code = 'A' if vals.get('tax_type') == 'tax' else 'B'
            if not vals.get('parent_sale_order_id'):
                vals['name'] = get_dynamic_sequence(self, 'SQ', short_code) or _('New')
            else:
                vals['name'] = get_dynamic_sequence(self, 'SOP', short_code) or _('New')
        return super(SaleOrder, self).create(vals_list)

    # for report_py3o
    def get_print_time(self):
        utc_now = datetime.utcnow()
        real_time = utc_now + timedelta(hours=6, minutes=30)
        return real_time.strftime("%H:%M:%S")

    @api.constrains('order_line')
    def _check_order_line(self):
        if not self.parent_sale_order_id:
            if not self.order_line :
                raise UserError(_("You cannot save a Sale Order without at least one order line."))

    def _compute_user_id(self):
        for order in self:
            order.user_id = self.env.user.id

    @api.onchange('partner_id')
    def _onchange_partner_sale_person(self):
        for order in self:
            order.employee_id = order.partner_id.employee_id.id if order.partner_id.employee_id else None
            order.team_id = order.partner_id.team_id.id if order.team_id else None

class SaleOrderLine(models.Model):
    _inherit = "sale.order.line"

    close_reason_id = fields.Many2one('sale.order.reason', string="Close Reason", copy=False, tracking=True)

    def action_close_with_reason_dialog(self):
        self.ensure_one()
        action = (
            "self.env['sale.order.line'].browse(%d).with_context"
            "({'reason_operation': 'line_close'}).action_set_reason()"
        ) % self.id
        return self.with_context(reason_operation='line_close').env['dialog.box.wizard'].open_dialog(
            _("Please enter a reason to close this order line."),
            action, _("Order Line Close Reason"), confirm_text=True,
        )

    def action_set_reason(self):
        self.ensure_one()
        if self.env.context.get('reason_operation') != 'line_close':
            raise UserError(_("Invalid reason operation."))
        reason = self.env['sale.order.reason'].browse(self.env.context.get('reason_id')).exists()
        if not reason or reason.reason_type != 'line_close' or not reason.active:
            raise UserError(_("Select a valid reason from the configured master data."))
        self.write({'close_reason_id': reason.id})
        return self.with_context(skip_close_reason=True).action_close()

    base_uom = fields.Char('Base UOM', store=True)
    remark = fields.Char('Remark')
    sale_uom_id = fields.Many2one('uom.uom', string="Sale UOM", related='product_id.sale_uom_id')
    sale_qty = fields.Float(string="Sale Qty", digits='Product Unit of Measure')
    product_code = fields.Char(
        string="Product Code",
        related='product_id.default_code',
        store=True
    )
    is_confirm = fields.Boolean(
        related="order_id.is_confirm",
        store=True,
        readonly=True
    )
    old_uom = fields.Many2one('uom.uom', string='Old UOM')
    # hide_sale_qty_uom = fields.Boolean(
    #     compute="_compute_hide_sale_qty_uom",
    # )
    #
    # @api.depends('product_id')
    # def _compute_hide_sale_qty_uom(self):
    #     for line in self:
    #         line.hide_sale_qty_uom = (
    #                 line.product_id.categ_id.default_uom_category_id
    #                 and line.product_id.categ_id.default_uom_category_id.name == 'TON only'
    #                 and line.product_id.inventory_uom_id
    #                 and line.product_id.inventory_uom_id.name == 'TON'
    #         )
    # @api.onchange('product_uom')
    # def _onchange_product_uom_adjust_qty(self):
    #     for line in self:
    #         if not line.product_id or not line.product_uom:
    #             continue
    #         new_uom = line.product_uom
    #         old_uom = line.old_uom if line.old_uom else line.product_id.uom_id
    #         if new_uom != old_uom:
    #             line.product_uom_qty = old_uom._compute_quantity(
    #                     line.product_uom_qty,
    #                     new_uom,
    #                     rounding_method='HALF-UP'
    #                 )
    #         line.old_uom = line.product_uom.id
    @api.onchange('product_uom')
    def _onchange_product_uom_adjust_qty(self):
        for line in self:
            if not line.product_id or not line.product_uom:
                continue
            new_uom = line.product_uom
            old_uom = line.old_uom if line.old_uom else line.product_id.uom_id
            if new_uom == line.sale_uom_id:
                line.product_uom_qty = line.sale_qty
            elif new_uom != old_uom:
                line.product_uom_qty = old_uom._compute_quantity(
                        line.product_uom_qty,
                        new_uom,
                        rounding_method='HALF-UP'
                    )
            line.old_uom = line.product_uom.id

    @api.onchange('order_id')
    def _onchange_order_id_set_analytic(self):
        for line in self:
            department = line.order_id.department_id
            if department and department.analytic_distribution:
                line.analytic_distribution = department.analytic_distribution

