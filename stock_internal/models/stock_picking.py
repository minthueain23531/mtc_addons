from odoo import models, fields, api, _
from odoo.addons.dynamic_sequence_by_model.dynamic_sequence_by_model import (
    get_dynamic_sequence,

)
from datetime import date, datetime,timedelta
from bs4 import BeautifulSoup
from odoo.addons.report_xlsx_helper.models.report_helper import ReportHelperMixin


class StockPicking(models.Model,ReportHelperMixin):
    _inherit = 'stock.picking'
    _description = "Stock Picking"

    already_picking_list = fields.Boolean(string="Already Picking List?", default=True)
    warranty_date = fields.Date('Warranty Date')
    floor = fields.Char(string='Floor')
    employee_id = fields.Many2one('hr.employee', string='Contact')
    is_tc_approve = fields.Boolean(string='Is TC Approve', default=False)
    use_transportation_charges = fields.Boolean(
        string='Use Transportation Charges',
        compute='_compute_use_transportation_charges'
    )
    tc_note = fields.Char(string='TC Note')

    payment_method = fields.Selection([("cash", "Cash"),
                                     ("credit", "Credit")], string='Payment Method', compute='compute_term_values', store=True)
    price_term = fields.Char(string='Price Term')
    weighing = fields.Char(string='Weighing')
    term_locations = fields.Char(string="Stock Location")
    term_delivery = fields.Char('Term Delivery')
    payment_term_id = fields.Many2one('account.payment.term', string="Payment Term")
    validity_date = fields.Date(string="Validity")

    loading_at = fields.Char(string="loading at")
    unloading_at = fields.Char(string="Unloading to")
    delivery_date = fields.Date('Delivery Date')
    tc_info = fields.Char(string="TC")
    other_service = fields.Char(string="Other Service")
    contact_info = fields.Char(string="Contact Info")
    truck_info = fields.Char(string="Truck Info")
    tc_document_id = fields.Many2one('documents.document', string="TC Link", domain="[('folder_id','!=',None)]")
    backup_data_ref = fields.Char(string="Back Data Ref", tracking=True)
    show_lot_warning = fields.Boolean(compute='compute_show_lot_warning', store=True)
    sap_no_ref = fields.Char(string="SAP No Reference")
    tc_approve_status = fields.Char(string="TC Approve",compute="_compute_tc_approve_status")
    note_html_to_text = fields.Text('Notes',tracking=True)
    can_edit_qty = fields.Boolean(string='Can Edit Qty', compute='_compute_can_edit_qty', default=False)
    invoice_no = fields.Char(string="Invoice Number",compute='_compute_invoice_info')
    invoice_date = fields.Date(string="Invoice Date",compute='_compute_invoice_info')

    @api.depends(
        'sale_id',
        'sale_id.invoice_ids',
        'sale_id.invoice_ids.name',
        'sale_id.invoice_ids.invoice_date',
        'sale_id.invoice_ids.state',
    )
    def _compute_invoice_info(self):
        for rec in self:
            rec.invoice_no = False
            rec.invoice_date = False

            if rec.sale_id:
                invoice = rec.sale_id.invoice_ids.filtered(
                    lambda inv: inv.move_type == 'out_invoice'
                                and inv.state == 'posted'
                )[:1]

                if invoice:
                    rec.invoice_no = invoice.name
                    rec.invoice_date = invoice.invoice_date

    @api.depends('move_ids_without_package', 'move_ids_without_package.product_id', 'move_ids_without_package.check_lot_done')
    def compute_show_lot_warning(self):
        for rec in self:
            result = False
            to_lot_count = len(rec.move_ids_without_package.filtered(lambda x: x.product_id.tracking != 'none'))
            done_lot_count = len(rec.move_ids_without_package.filtered(lambda x: x.product_id.tracking != 'none' and x.check_lot_done))
            if to_lot_count != done_lot_count:
                result = True
            rec.show_lot_warning = result

    @api.depends('payment_term_id')
    def compute_term_values(self):
        for rec in self:
            payment_method = 'credit'
            if rec.payment_term_id:
                if rec.payment_term_id.name == 'Immediate Payment':
                    payment_method = 'cash'
            rec.payment_method = payment_method

    def button_validate(self):
        """Override the validate button to set warranty_date to today's date."""
        if self.picking_type_id.code == 'outgoing':
            self.move_ids_without_package.check_stock_balance_qty()

        res = super(StockPicking, self).button_validate()
        for picking in self:
            picking.warranty_date = date.today()
            if picking.state == 'done' and picking.picking_type_id.code == 'incoming':
                picking._sync_move_line_measure_values_to_lots()
        return res

    def _sync_move_line_measure_values_to_lots(self):
        for picking in self:
            for move_line in picking.move_line_ids.filtered('lot_id'):
                move_line.lot_id.write({
                    'total_meter': move_line.total_meter,
                    'meter_pr_mt': move_line.meter_pr_mt,
                    'total_ft': move_line.total_ft,
                    'ft_per_mt': move_line.ft_per_mt,
                })

    def action_confirm(self):
        if (
                not self.env.context.get('skip_internal_transfer_operation_type_warning')
                and any(picking.picking_type_id.code == 'internal' for picking in self)
        ):
            return {
                'name': _('Confirm Operation Type'),
                'type': 'ir.actions.act_window',
                'res_model': 'internal.transfer.operation.type.warning.wizard',
                'view_mode': 'form',
                'views': [(False, 'form')],
                'target': 'new',
                'context': {
                    'default_picking_ids': self.ids,
                },
            }
        return super().action_confirm()


    # @api.model
    # def create(self, vals):
    #     if vals.get('return_id'):
    #         picking = self.env['stock.picking'].browse(vals['return_id'])
    #         operation_type = self.env['stock.picking.type'].browse(picking.picking_type_id.id).code
    #         if operation_type == 'outgoing':
    #             vals["name"] = get_dynamic_sequence(self, "DOR", "") or _("New")
    #         elif operation_type == 'incoming':
    #             vals["name"] = get_dynamic_sequence(self, "GRNR", "") or _("New")
    #     else:
    #         operation_type = self.env['stock.picking.type'].browse(vals.get('picking_type_id')).code
    #         if operation_type == 'outgoing':
    #             vals["name"] = get_dynamic_sequence(self, "DO", "") or _("New")
    #         elif operation_type == 'incoming':
    #             vals["name"] = get_dynamic_sequence(self, "GRN", "") or _("New")
    #         elif operation_type == 'internal':
    #             vals["name"] = get_dynamic_sequence(self, "INT", "") or _("New")
    #     return super(StockPicking, self).create(vals)

    def action_tc_approve(self):
        pass

    # for report_py3o
    def get_total_qty(self):
        return sum(line.quantity for rec in self for line in rec.move_ids_without_package)

    def get_total_demand(self):
        return sum(line.base_qty for rec in self for line in rec.move_ids_without_package)

    # for report_py3o
    def get_print_time(self):
        utc_now = datetime.utcnow()
        real_time = utc_now + timedelta(hours=6, minutes=30)
        return real_time.strftime("%H:%M:%S")

    def _change_html_to_char(self):
        note = self.note
        if note:
            soup = BeautifulSoup(note, 'html.parser')
            plain_text_term = soup.get_text()
            return plain_text_term

    # show tc status in list view
    def _compute_tc_approve_status(self):
        for rec in self:
            rec.tc_approve_status = "Approved" if rec.is_tc_approve else ""

    def _compute_can_edit_qty(self):
        for rec in self:
            if self.env.user.has_groups('stock_internal.allow_edit_qty'):
                rec.can_edit_qty = True
            else:
                rec.can_edit_qty = False
