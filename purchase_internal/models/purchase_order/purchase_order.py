from odoo import models, fields, api, _
from odoo.exceptions import UserError, ValidationError
from odoo.addons.dynamic_sequence_by_model.dynamic_sequence_by_model import get_dynamic_sequence
from datetime import date, datetime, timedelta
from odoo.tools.float_utils import float_is_zero
from bs4 import BeautifulSoup
from odoo.addons.report_xlsx_helper.models.report_helper import ReportHelperMixin
from collections import defaultdict
from odoo.tools.float_utils import float_repr


class PurchaseOrder(models.Model, ReportHelperMixin):
    _inherit = "purchase.order"
    _description = "Purchase Order"
    # These fields are created for  purchase order view

    purchase_request_id = fields.Many2one('purchase.request', string="PR No")
    reference_no = fields.Char(string='Reference No')
    reference_date = fields.Date(string='Reference Date')
    purchase_type_id = fields.Many2one('supplier.type', string="Purchase Type")
    order_type = fields.Many2one(
        'order.type',
        string='Order Type',
        tracking=True
    )
    exchange_rate = fields.Float(string='Exchange Rate', default=1.0, tracking=True, compute='_compute_exchange_rate')
    contact_number = fields.Char(string='Contact Number')
    reason = fields.Char('Reason')
    purchase_requests = fields.Char(string="PR No.", compute="_compute_purchase_requests", store=False)
    quotation_name = fields.Char(string='Quotation Name', default='New')
    vendor_address = fields.Char(string="Vendor Address")
    tax_type = fields.Selection([('none', 'None'), ('tax', 'Tax')], string='Tax Type')
    trade_term_id = fields.Many2one('trade.term', string='Trade Terms')
    mill = fields.Char(string='Mill')
    shipment_date = fields.Datetime(string='Shipment Date')
    shipment = fields.Char(string='Shipment Date')
    pr_request_line_ids = fields.One2many(
        "purchase.request.line",
        compute="_compute_pr_request_line_ids",
        string="PR Lines"
    )
    request_type_ids = fields.Char(
        string="Request Type",
        compute="_compute_request_type_ids",
        store=False,
    )
    payment_request_count = fields.Integer(
        string="Payment Requests",
        compute="_compute_payment_request_count"
    )
    backup_data_ref = fields.Char(string="Back Data Ref", tracking=True)
    country_id = fields.Many2one('res.country', string='Country Origin')
    standard = fields.Char(string='Standard')
    invoice_method = fields.Many2one('invoice.method', string='Invoice Method')
    port_of_loading = fields.Char(string='Port of Loading', tracking=True)
    quantity_tolerance = fields.Char(string="Quantity Tolerance")
    weight_tolerance = fields.Char(string="Weight Tolerance")
    total_qty_by_uom = fields.Text(
        string="Doc Qty (total)",
        compute="_compute_total_qty_by_uom",
        readonly=True,
        store=False,
    )
    purchase_sequence_type_id = fields.Many2one('purchase.sequence.type', string="Purchase Sequence Type")

    @api.depends("order_line.product_qty", "order_line.product_uom")
    def _compute_total_qty_by_uom(self):
        """
        Compute total quantities grouped by DOC UOM across all lines.
        """
        for record in self:
            totals = defaultdict(float)
            for line in record.order_line:
                if line.product_uom:
                    totals[line.product_uom.display_name] += line.product_qty
            precision = self.env['decimal.precision'].precision_get(
                'Product Unit of Measure'
            )
            # Prepare a nice string to display
            record.total_qty_by_uom = ", ".join(
                [
                    f"{float_repr(product_qty, precision)} {product_uom}"
                    for product_uom, product_qty in totals.items()
                ]
            )

    def action_view_payment_requests(self):
        self.ensure_one()

        lines = self.env['payment.request.line'].search([
            ('purchase_ids', 'in', self.id)
        ])

        payment_requests = lines.mapped('request_id')

        return {
            'type': 'ir.actions.act_window',
            'name': 'Payment Requests',
            'res_model': 'payment.request',
            'view_mode': 'list,form',
            'domain': [('id', 'in', payment_requests.ids)],
            'context': {
                'create': False
            }
        }

    def _compute_payment_request_count(self):
        PaymentRequestLine = self.env['payment.request.line']
        for po in self:
            po.payment_request_count = PaymentRequestLine.search_count([
                ('purchase_ids', 'in', po.id)
            ])

    @api.depends('requisition_id')
    def _compute_request_type_ids(self):
        for rec in self:
            rec.request_type_ids = rec.requisition_id.request_type_ids if rec.requisition_id else ''

    def _compute_pr_request_line_ids(self):
        for rec in self:
            lines = rec.requisition_id.purchase_request_ids.mapped('request_line_ids')
            rec.pr_request_line_ids = [(6, 0, lines.ids)]

    @api.depends('currency_id')
    def _compute_exchange_rate(self):
        # for rec in self:
        #     rec.exchange_rate = rec.currency_rate
        for rec in self:
            if rec.company_currency_id == rec.currency_id:
                rec.exchange_rate = 1
            else:
                rec.exchange_rate = rec.currency_id._convert(1, rec.company_currency_id, rec.company_id,
                                                             (rec.date_order or fields.Datetime.now()).date())

    @api.onchange('partner_id')
    def _onchange_partner_id(self):
        for order in self:
            if order.partner_id and order.partner_id.contact_address:
                add_format = '%(street)s\n%(street2)s\n%(city)s %(state_code)s %(zip)s\n%(country_name)s'
                partner = order.partner_id
                args = defaultdict(str, {
                    'street': partner.street or '',
                    'street2': partner.street2 or '',
                    'city': partner.city or '',
                    'zip': partner.zip or '',
                    'state_code': partner.state_id.code or '',
                    'country_name': partner._get_country_name(),
                })
                order.vendor_address = add_format % args
            else:
                # keep existing value so user can type manually
                order.vendor_address = False

    @api.depends('requisition_id')
    def _compute_purchase_requests(self):
        for order in self:
            if order.requisition_id and order.requisition_id.purchase_request_ids:
                order.purchase_requests = ', '.join(order.requisition_id.purchase_request_ids.mapped('name'))
                order.country_id = order.requisition_id.country_id
                order.standard = order.requisition_id.standard
                order.invoice_method = order.requisition_id.invoice_method
                order.port_of_loading = order.requisition_id.port_of_loading
                order.quantity_tolerance = order.requisition_id.quantity_tolerance
                order.weight_tolerance = order.requisition_id.weight_tolerance
            else:
                order.purchase_requests = ''
                order.country_id = ''
                order.standard = ''
                order.invoice_method = ''
                order.port_of_loading = ''
                order.quantity_tolerance = ''
                order.weight_tolerance = ''
    def _compute_display_name(self):
        for order in self:
            if order.state in ["draft", "sent"] and order.quotation_name:
                order.display_name = order.quotation_name
            else:
                order.display_name = order.name

    def name_get(self):
        result = []
        for order in self:
            if order.state in ["draft", "sent"] and order.quotation_name:
                display_name = order.quotation_name
            else:
                display_name = order.name
            result.append((order.id, display_name))
        return result

    def button_confirm(self):
        if self.requisition_id:
            requisition = self.requisition_id
            short_code = requisition.purchase_sequence_type_id.short_code
            self.purchase_sequence_type_id = requisition.purchase_sequence_type_id.id
            self.name = get_dynamic_sequence(self, 'PO', short_code) or _('New')
        return super().button_confirm()

    @api.model_create_multi
    def create(self, vals):
        for val in vals:
            if self._context.get('default_requisition_id'):
                requisition = self.env['purchase.requisition'].browse(self._context.get('default_requisition_id'))
                short_code = requisition.purchase_sequence_type_id.short_code
                val['quotation_name'] = get_dynamic_sequence(self, 'PQ', short_code) or _('New')
                # val['name'] = get_dynamic_sequence(self, 'PO', short_code) or _('New')
            val['name'] = '/'
        return super(PurchaseOrder, self).create(vals)

    def action_cancel_wizard(self):
        # Confirmation Msg
        res = self.env['dialog.box.wizard'].open_dialog(
            message='Are You Sure to Cancel?',
            action='self.env["purchase.order"].browse(%(val)s).with_context({"rollback": True,"name": "%(name)s"}).button_cancel()' % {
                'val': self.id,
                'name': self.name},
            title='Confirm request:',
            mode='cancel_confirm',
            confirm_text=True,
        )
        return res

    def button_cancel(self):
        res = super().button_cancel()
        name = self.env.context.get('name')
        if name:
            self.write({'reason': name})
        return res

    # for report py3o
    def _change_html_to_char(self):
        note = self.notes
        if note:
            soup = BeautifulSoup(note, 'html.parser')
            plain_text_term = soup.get_text()
            return plain_text_term

    # @api.model_create_multi
    # def create(self, vals):
    #
    #     for val in vals:
    #         order_type_id = val.get('order_type')
    #         if not order_type_id:
    #             raise ValidationError(_("Order Type is required to create a Purchase Order."))
    #
    #         order_type = self.env['order.type'].browse(order_type_id)
    #         if not order_type.exists():
    #             raise ValidationError(_("Invalid Order Type."))
    #
    #         company_id = val.get('company_id', self.env.company.id)
    #         sequence_code = f'purchase.order.{order_type.short_code}.{company_id}'
    #         sequence = self.env['ir.sequence'].search([
    #             ('code', '=', sequence_code),
    #             ('company_id', '=', company_id)
    #         ], limit=1)
    #
    #         if not sequence:
    #             # Create the sequence dynamically if it does not exist
    #             sequence = self.env['ir.sequence'].create({
    #                 'name': f'Purchase Order {order_type.short_code} Sequence for Company {company_id}',
    #                 'code': sequence_code,
    #                 'prefix': f'{order_type.short_code}/',
    #                 'padding': 6,
    #                 'number_increment': 1,
    #                 'company_id': company_id,
    #             })
    #
    #         # Generate the sequence and assign it to the name field
    #         val['name'] = self.env['ir.sequence'].next_by_code(sequence_code)
    #
    #     return super(PurchaseOrder, self).create(vals)

    # @api.onchange('exchange_rate')
    # def _onchange_exchange_rate(self):
    #     if self.currency_id and self.currency_id != self.company_id.currency_id:
    #         if self.exchange_rate <= 0:
    #             raise UserError("Exchange rate must be greater than zero.")
    #         # Update the currency rate
    #         self._update_currency_rate()

    # def _update_currency_rate(self):
    #     """Update the currency rate in res.currency."""
    #     for rec in self:
    #         if rec.currency_id and rec.currency_id != rec.company_id.currency_id:
    #             rate_date = fields.Date.today()
    #             # Get or create the currency rate entry
    #             currency_rate_obj = self.env['res.currency.rate'].search([
    #                 ('currency_id', '=', rec.currency_id.id),
    #                 ('name', '=', rate_date),
    #             ], limit=1)
    #             if currency_rate_obj:
    #                 currency_rate_obj.rate = 1 / rec.exchange_rate
    #             else:
    #                 self.env['res.currency.rate'].create({
    #                     'currency_id': rec.currency_id.id,
    #                     'rate': 1 / rec.exchange_rate,
    #                     'name': rate_date,
    #                     'company_id': rec.company_id.id,
    #                 })

    @api.onchange('tax_type')
    def _onchange_tax_type(self):
        for rec in self:
            for line in rec.order_line:
                if not line.taxes_id:
                    line.taxes_id = line.product_id.taxes_id if rec.tax_type == 'tax' else None

    @api.onchange('partner_id', 'company_id')
    def onchange_partner_id(self):
        super(PurchaseOrder, self).onchange_partner_id()

        if self.requisition_id:
            self.payment_term_id = self.requisition_id.payment_term_id.id

    @api.onchange('requisition_id')
    def _onchange_requisition_id(self):
        super(PurchaseOrder, self)._onchange_requisition_id()  # Call parent method
        if self.requisition_id:
            # self.purchase_request_id = self.requisition_id.purchase_request_id
            self.order_type = self.requisition_id.order_type
            self.trade_term_id = self.requisition_id.trade_term_id
            self.mill =self.requisition_id.mill
            self.shipment = self.requisition_id.shipment
            self.exchange_rate = self.requisition_id.exchange_rate
            self.date_planned = fields.Date.today()
            self.date_order = self.requisition_id.quotation_date
            self.reason = self.requisition_id.reason
            self.purchase_sequence_type_id = self.requisition_id.purchase_sequence_type_id
            lines = []
            for line in self.requisition_id.line_ids:
                val = {
                    'product_id': line.product_id.id,
                    'product_qty': line.product_qty,
                    'product_uom': line.product_uom_id.id,
                    'is_foc':line.is_foc,
                    'price_unit': line.price_unit,
                    'ref_id': line.id,
                    'remark': line.remark,
                    'date_planned': fields.Date.today(),
                    'analytic_distribution': line.analytic_distribution,
                }
                if line.tax_ids:
                    val.update({'taxes_id': [(6, 0, line.tax_ids.ids)]})
                lines.append((0, 0, val))
            self.order_line = [(5, 0, 0)] + lines
            self.tax_type = self.requisition_id.tax_type

    def _prepare_invoice(self):
        """Prepare the dict of values to create the new invoice for a purchase order."""
        res = super(PurchaseOrder, self)._prepare_invoice()
        self.ensure_one()
        res.update({'order_type_id': self.order_type.id})
        return res

    # for report_py3o
    def get_print_time(self):
        utc_now = datetime.utcnow()
        real_time = utc_now + timedelta(hours=6, minutes=30)
        return real_time.strftime("%H:%M:%S")

    #     for report py3o
    def get_contact_person(self):
        for record in self:
            if record.partner_id:
                contacts = record.partner_id.child_ids
                if contacts:
                    contact_person = ", ".join(contacts.mapped("name"))
                else:
                    contact_person = ''
                return contact_person

    @api.constrains('order_line')
    def _check_subcontract_lines(self):
        for order in self:
            # Only consider non-service lines
            product_lines = order.order_line.filtered(lambda l: l.product_id.type != 'service')

            if not product_lines:
                continue  # nothing to check

            # Recompute is_subcontract dynamically
            product_lines._compute_is_subcontract()

            # Check which lines are subcontract
            subcontract_lines = product_lines.filtered(
                lambda l: l.is_subcontract and not float_is_zero(l.product_qty,
                                                                 precision_rounding=l.product_uom.rounding)
            )

            # If at least one line is subcontract
            if subcontract_lines:
                # If there are other non-service lines that are NOT subcontract
                other_lines = product_lines - subcontract_lines
                if other_lines:
                    raise ValidationError(
                        _("If any line is subcontract, all non-service lines must be subcontract lines.")
                    )

    has_returned_resupply = fields.Boolean(
        string="Has Returned Resupply",
        help="Check if return resupply has been created",
        default=False,
    )
    return_resupply_picking_count = fields.Integer(
        string="Return Resupply Count",
        compute='_compute_return_resupply_picking_count',
        help="Count of return resupply transfers"
    )

    @api.depends('picking_ids', 'picking_ids.state', 'picking_ids.origin')
    def _compute_return_resupply_picking_count(self):
        """Count return resupply pickings for this PO"""
        for order in self:
            return_pickings = order._get_return_resupply_pickings()
            order.return_resupply_picking_count = len(return_pickings)

    def _get_return_resupply_pickings(self):
        """Get all return resupply pickings for this PO"""
        self.ensure_one()
        return self.env['stock.picking'].search([
            ('origin', '=', self.name),
            ('picking_type_code', '=', 'internal'),
            '|',
            ('name', 'ilike', 'Return'),
            ('move_ids.name', 'ilike', 'Return:')
        ])

    def action_view_return_resupply(self):
        """View return resupply transfers"""
        self.ensure_one()
        return_pickings = self._get_return_resupply_pickings()

        action = self.env.ref('stock.action_picking_tree_all').read()[0]

        if len(return_pickings) > 1:
            action['domain'] = [('id', 'in', return_pickings.ids)]
        elif len(return_pickings) == 1:
            action['views'] = [(self.env.ref('stock.view_picking_form').id, 'form')]
            action['res_id'] = return_pickings.id
        else:
            action = {'type': 'ir.actions.act_window_close'}

        return action

    def action_return_resupply(self):
        """
        Create internal transfer to return remaining components
        from subcontracting location to main warehouse
        """
        self.ensure_one()

        if not self.order_line.filtered(lambda l: l.is_subcontract):
            raise UserError(_('This is not a subcontracting purchase order.'))

        resupply_pickings = self._get_subcontracting_resupplies().filtered(
            lambda p: p.state == 'done'
        )
        if not resupply_pickings:
            raise UserError(_('No completed resupply transfers found for this purchase order.'))

        first_resupply = resupply_pickings[0]
        main_location = first_resupply.location_id
        subcontracting_location = first_resupply.location_dest_id

        if not main_location or not subcontracting_location:
            raise UserError(_('Unable to determine source and destination locations from resupply pickings.'))

        reception_moves = self.picking_ids.filtered(
            lambda p: p.picking_type_code == 'incoming'
        ).mapped('move_ids').filtered(lambda m: m.is_subcontract)

        # bom = False
        # if resupply_pickings:
        #     bom = resupply_pickings.move_ids[0]._get_subcontract_bom()
        #
        # for move in resupply_pickings.move_ids:
        #     product = move.product_id
        #
        #     bom_uom = False
        #     if bom:
        #         bom_line = bom.bom_line_ids.filtered(lambda l: l.product_id == product)
        #         if bom_line:
        #             bom_uom = bom_line[0].product_uom_id
        bom = False
        bom_uom = False
        if reception_moves:
            bom = reception_moves[0]._get_subcontract_bom()
            if bom:
                bom_uom = bom.product_uom_id

        # Collect components that need to be returned
        components_to_return = []
        qty_sent = 0
        for picking in resupply_pickings:
            for move in picking.move_ids:
                product = move.product_id
                qty_sent += move.quantity
                sent_uom = move.product_uom

                # Convert sent quantity to BOM UOM if BOM exists and UOM is different
                if bom_uom and sent_uom != bom_uom:
                    qty_sent = sent_uom._compute_quantity(
                        qty_sent,
                        bom_uom,
                        rounding_method='HALF-UP'
                    )
                    sent_uom = bom_uom

                reception_pickings = self.picking_ids.filtered(
                    lambda p: p.picking_type_code == 'incoming' and p.state == 'done'
                )

                qty_consumed = 0
                for reception in reception_pickings:
                    consumed_moves = reception.move_ids.filtered(
                        lambda m: m.product_id == product and m.state == 'done'
                    )
                    for consumed_move in consumed_moves:
                        consumed_qty = consumed_move.quantity
                        consumed_uom = consumed_move.product_uom

                        # Convert consumed quantity to BOM UOM if BOM exists and UOM is different
                        if bom_uom and consumed_uom != bom_uom:
                            consumed_qty = consumed_uom._compute_quantity(
                                consumed_qty,
                                bom_uom,
                                rounding_method='HALF-UP'
                            )

                        qty_consumed += consumed_qty

                # Calculate remaining quantity
                remaining_qty = qty_sent - qty_consumed

                if remaining_qty > 0:
                    quant_qty = self.env['stock.quant']._get_available_quantity(
                        product,
                        subcontracting_location,
                        lot_id=None,
                        package_id=None,
                        owner_id=None,
                        strict=False
                    )
                    return_qty = min(remaining_qty, quant_qty)

                    if return_qty > 0:
                        # Determine the UOM for return picking - use BOM UOM if available
                        return_uom = bom_uom if bom_uom else sent_uom

                        components_to_return.append({
                            'product_id': product,
                            'quantity': return_qty,
                            'uom_id': return_uom
                        })

        if not components_to_return:
            raise UserError(_(
                'No remaining products found at subcontracting location. '
                'All components have been consumed or already returned.'
            ))

        warehouse = self.env['stock.warehouse'].search([
            ('lot_stock_id', '=', main_location.id)
        ], limit=1)

        if not warehouse:
            warehouse = main_location.warehouse_id

        if not warehouse:
            raise UserError(_('Unable to determine warehouse from main location.'))

        picking_type = self.env['stock.picking.type'].search([
            ('warehouse_id', '=', warehouse.id),
            ('code', '=', 'internal')
        ], limit=1)

        if not picking_type:
            raise UserError(_('Internal transfer type not found for warehouse %s') % warehouse.name)

        picking_vals = {
            'picking_type_id': picking_type.id,
            'location_id': subcontracting_location.id,
            'location_dest_id': main_location.id,
            'origin': self.name,
            'move_ids': []
        }

        # Create stock moves for each component
        for component in components_to_return:
            move_vals = {
                'name': _('Return: %s') % component['product_id'].name,
                'product_id': component['product_id'].id,
                'product_uom_qty': component['quantity'],
                'product_uom': component['uom_id'].id,
                'location_id': subcontracting_location.id,
                'location_dest_id': main_location.id,
            }
            picking_vals['move_ids'].append((0, 0, move_vals))

        # Create the picking
        new_picking = self.env['stock.picking'].create(picking_vals)
        new_picking.action_confirm()
        self.has_returned_resupply = True

        # Return action to open the created picking
        return {
            'name': _('Return Resupply Transfer'),
            'type': 'ir.actions.act_window',
            'res_model': 'stock.picking',
            'view_mode': 'form',
            'res_id': new_picking.id,
            'target': 'current',
        }

    def _prepare_picking(self):
        vals = super()._prepare_picking()

        request_type = self.env['mr.request.type'].search([
            ('name', '=', self.request_type_ids)
        ], limit=1)

        vals.update({
            'order_type_id': self.order_type.id if self.order_type else False,
            'request_type_id': request_type.id if request_type else False,
        })

        return vals

    def _get_subcontracting_resupplies(self):
        pickings = super()._get_subcontracting_resupplies()

        for picking in pickings:
            picking.write({
                'order_type_id': self.order_type.id if self.order_type else False,
            })

            request_type = self.env['mr.request.type'].search([
                ('name', '=', self.request_type_ids)
            ], limit=1)

            picking.write({
                'request_type_id': request_type.id if request_type else False,
            })

        return pickings


class PurchaseOrderSequence(models.Model):
    _inherit = 'ir.sequence'

    @api.model
    def _create_sequence_for_order_type(self, short_code, company_id):
        "This function is to create a sequence for a specific company"
        seq_code = f'purchase.order.{short_code}.{company_id}'
        if not self.search([('code', '=', seq_code), ('company_id', '=', company_id)]):
            self.create({
                'name': f'Purchase Order {short_code} Sequence for Company {company_id}',
                'code': seq_code,
                'implementation': 'no_gap',
                'prefix': f'{short_code}/{company_id}/',
                'padding': 6,
                'number_increment': 1,
                'company_id': company_id,
            })


class PurchaseOrderLine(models.Model):
    _inherit = 'purchase.order.line'

    # These fields are created for  purchase order line view

    no = fields.Integer(string='No.', compute='_compute_no', store=True)
    grade = fields.Char(string='Grade')
    product_code = fields.Char(
        string="Product Code",
        related='product_id.default_code',
        store=True
    )
    product_grade = fields.Many2one('product.grade', string='Grade', related='product_id.product_grade')
    specification = fields.Char(string='Specification', related='product_id.specification')
    brand = fields.Char(string='Manufacturer/Brand')
    brand_id = fields.Many2one(
        "product.brand", string="Manufacturer/Brand", related="product_id.brand_id"
    )
    coating_id = fields.Many2one(
        "product.coating", string='coating', related="product_id.coating_id"
    )
    co = fields.Char(string='CO')
    country_of_origin = fields.Many2one(
        'res.country',
        'Country Origin', related='product_id.country_of_origin'
    )
    remark = fields.Char(string='Remark')
    is_subcontract = fields.Boolean(
        string="Is Subcontract",
        compute="_compute_is_subcontract",
        store=False  # not stored, always dynamic
    )
    thickness = fields.Float(related='product_id.thick', store=True)
    width = fields.Float(related='product_id.width', store=True)
    density = fields.Float(related='product_id.density', store=True)
    length = fields.Float(related='product_id.length', store=True)
    ref_id = fields.Integer('Ref ID')

    sec_uom = fields.Float(string='Secondary Qty')
    sec_product_uom = fields.Many2one('uom.uom', string='Secondary UoM')
    base_uom = fields.Char('Base UOM', store=True)

    # def qty_unit_convertor(self, field):
    #     if self.product_id and self.product_uom and self.product_id.allow_uom_ids and len(
    #             self.product_id.allow_uom_ids) == 2:
    #         if self.product_uom:
    #             sec_uom_uom_id = self.product_id.allow_uom_ids - self.product_uom
    #             if sec_uom_uom_id and len(sec_uom_uom_id) == 1:
    #                 if field == 'sec_uom':
    #                     self.product_qty = sec_uom_uom_id._compute_quantity(self.sec_uom, self.product_uom,
    #                                                                         rounding_method='HALF-UP')
    #                     self.sec_product_uom = sec_uom_uom_id.id
    #                 elif field == 'product_qty':
    #                     self.sec_uom = self.product_uom._compute_quantity(self.product_qty, sec_uom_uom_id,
    #                                                                  rounding_method='HALF-UP')
    #
    # @api.onchange('product_qty')
    # def qty_unit_convertor_product_qty(self):
    #     for rec in self:
    #         rec.qty_unit_convertor('product_qty')
    #
    # @api.onchange('sec_uom')
    # def qty_unit_convertor_sec_uom(self):
    #     for rec in self:
    #         rec.qty_unit_convertor('sec_uom')

    @api.depends('product_qty', 'product_uom', 'company_id', 'order_id.partner_id', 'order_id.requisition_id')
    def _compute_price_unit_and_date_planned_and_name(self):
        """Carry price_unit from requisition if present, else fallback to default behavior."""
        # Split lines with and without requisition
        lines_with_requisition = self.filtered(lambda l: l.order_id.requisition_id)
        lines_without_requisition = self - lines_with_requisition

        if lines_without_requisition:
            super(PurchaseOrderLine, lines_without_requisition)._compute_price_unit_and_date_planned_and_name()
        res = super(PurchaseOrderLine,
                    lines_without_requisition)._compute_price_unit_and_date_planned_and_name() if lines_without_requisition else None

        for line in lines_with_requisition:
            requisition = line.order_id.requisition_id
            req_line = requisition.line_ids.filtered(
                lambda l: l.product_id == line.product_id and l.product_uom_id == line.product_uom
            )

            if req_line:
                line.price_unit = req_line[0].price_unit
                if not line.name:
                    line.name = req_line[0].product_id.name

            else:
                super(PurchaseOrderLine, line)._compute_price_unit_and_date_planned_and_name()
        return res

    @api.depends(
        'product_id', 'product_qty', 'product_uom',
        'order_id.partner_id', 'order_id.company_id'
    )
    def _compute_is_subcontract(self):
        Bom = self.env['mrp.bom'].sudo()
        for line in self:
            is_sub = False

            if not line.order_id or not line.product_id or not line.product_uom:
                line.is_subcontract = False
                continue

            # Qty > 0
            rounding = line.product_uom.rounding or 1.0
            if float_is_zero(line.product_qty, precision_rounding=rounding):
                line.is_subcontract = False
                continue

            partner = line.order_id.partner_id.commercial_partner_id
            company = line.company_id or line.order_id.company_id

            # Find subcontract BoM for this product/template
            domain = [
                ('type', '=', 'subcontract'),
                ('company_id', 'in', [company.id if company else False, False]),
                '|', ('product_id', '=', line.product_id.id),
                ('product_tmpl_id', '=', line.product_id.product_tmpl_id.id),
            ]
            boms = Bom.search(domain, order='sequence, id')

            # Respect subcontractor restriction if set
            if boms.filtered(lambda b: not b.subcontractor_ids or partner in b.subcontractor_ids):
                is_sub = True

            line.is_subcontract = is_sub

    @api.depends('order_id.order_line')
    def _compute_no(self):
        for line in self:
            lines = line.order_id.order_line
            line.no = list(lines).index(line) + 1 if line in lines else 0

    def _prepare_account_move_line(self, move=False):
        res = super()._prepare_account_move_line(move=move)
        self.ensure_one()
        # aml_currency = move and move.currency_id or self.currency_id
        # date = move and move.date or fields.Date.today()

        # Get the stock move quantity for this purchase order line
        stock_move_qty = sum(self.move_ids.filtered(lambda m: m.state == 'done').mapped('qty'))

        # Use stock move quantity instead of qty_to_invoice
        quantity = stock_move_qty if stock_move_qty > 0 else self.qty_to_invoice

        # res = {
        #     'display_type': self.display_type or 'product',
        #     'name': self.env['account.move.line']._get_journal_items_full_name(self.name, self.product_id.display_name),
        #     'product_id': self.product_id.id,
        #     'product_uom_id': self.product_uom.id,
        #     'quantity': quantity,  # Use stock move quantity here
        #     'discount': self.discount,
        #     'price_unit': self.currency_id._convert(self.price_unit, aml_currency, self.company_id, date, round=False),
        #     'tax_ids': [(6, 0, self.taxes_id.ids)],
        #     'purchase_line_id': self.id,
        #     'is_downpayment': self.is_downpayment,
        # }
        res.update({'quantity': quantity})
        if self.analytic_distribution and not self.display_type:
            res['analytic_distribution'] = self.analytic_distribution
        return res

        # for report py3o

    def _get_tax_ids(self):
        tax = [x.name for x in self.taxes_id]
        return ", ".join(tax) if tax else ""

    # def _compute_tax_id(self):
    #     super()._compute_tax_id()
    #     for line in self:
    #         if not line.taxes_id:
    #             line.taxes_id = line.product_id.supplier_taxes_id if line.order_id.tax_type == 'tax' else None

    def _compute_tax_id(self):
        for line in self:
            line = line.with_company(line.company_id)
            fpos = line.order_id.fiscal_position_id or line.order_id.fiscal_position_id._get_fiscal_position(line.order_id.partner_id)
            # filter taxes by company
            taxes = line.product_id.supplier_taxes_id._filter_taxes_by_company(line.company_id)
            if not line.taxes_id and not line.order_id.requisition_id:
                line.taxes_id = fpos.map_tax(taxes)
