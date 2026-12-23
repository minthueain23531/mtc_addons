from odoo import api, fields, models, _
from odoo.cli.command import commands
from odoo.exceptions import ValidationError, UserError, AccessError
from odoo.addons.dynamic_sequence_by_model.dynamic_sequence_by_model import get_dynamic_sequence
from odoo.osv import expression
from datetime import date, datetime, timedelta
from collections import defaultdict
from odoo.addons.report_xlsx_helper.models.report_helper import ReportHelperMixin


class PurchaseRequisition(models.Model,ReportHelperMixin):
    _inherit = 'purchase.requisition'

    purchase_request_id = fields.Many2one('purchase.request')
    purchase_request_ids = fields.Many2many('purchase.request', string='Purchase Requests',
                                            required=True)
    purchase_request_names = fields.Char(
        string='Purchase Request No.',
        compute='_compute_purchase_request_names',
        store=True,
    )
    purchase_request_dates = fields.Char(
        string='Purchase Request Date',
        compute='_compute_purchase_request_dates',
        store=True,
    )
    pr_required_dates =fields.Char(string='PR required Date',
        compute='_compute_purchase_request_dates',
        store=True,)

    state = fields.Selection(
        selection_add=[
            ('picked', 'Picked'),
            ('confirmed', 'Approved'),
            ('quotation', 'Quotation'),
            ('reject', 'Rejected'),
        ],
        ondelete={
            'picked': 'set default',
            'confirmed': 'set default',
            'quotation': 'set default',
            'reject': 'set default',
        },
    )

    order_type = fields.Many2one(
        'order.type',
        string="Order Type",
        compute="_compute_order_type",
        store=True
    )
    has_po = fields.Boolean(string="Has Purchase Order", compute="_compute_has_po")
    requisition_type = fields.Selection([
        ('blanket_order', 'Blanket Order')],
        string='Agreement Type', required=True, default='blanket_order')
    picked = fields.Boolean(string="Picked", default=False)
    supplier_comparison_id = fields.Many2one('purchase.supplier.comparison', string="Comparison")
    reason = fields.Char('Reason')
    shipment_date = fields.Datetime(string='Shipment Date')
    invoice_method = fields.Many2one('invoice.method', string='Invoice Method')
    price_validity = fields.Float(string='Price Validity')
    price_validity_text = fields.Char(string='Price Validity')
    quotation_date = fields.Date(string="Quotation Date")
    company_currency_id = fields.Many2one(
        string='Company Currency',
        related='company_id.currency_id', readonly=True,
    )
    payment_term_id = fields.Many2one('account.payment.term', string='Payment Terms'
                                      )
    tax_type = fields.Selection([
        ('none', 'None'),
        ('tax', 'Tax'),
    ], string='Tax Type', required=True)

    exchange_rate = fields.Float(
        string='Exchange Rate',
        compute="_compute_exchange_rate",
        store=True,
        tracking=True,
    )
    mi_ref = fields.Char(string="Inquiry No.", compute="_get_inquiry_no", store=True)
    standard = fields.Char(string="Standard")
    port_of_loading = fields.Char('Port of Loading', tracking=True)
    quantity_tolerance = fields.Char(string="Quantity Tolerance")
    weight_tolerance = fields.Char(string="Weight Tolerance")
    untaxed_total = fields.Float(string="Untaxed Total", compute='_compute_tax_amount_total', store=True)
    total_tax = fields.Float(string="Tax", compute='_compute_tax_amount_total', store=True)
    code = fields.Char(string='Code')
    pr_request_line_ids = fields.One2many(
        "purchase.request.line",
        compute="_compute_pr_request_line_ids",
        string="PR Lines"
    )
    request_type_ids = fields.Char(
        string="Request Type",
        compute="_compute_request_type_id",
        store=True,
    )
    mr_line_ids = fields.Many2many(
        "material.requisition.items", 'comparison_pa_rel', 'pa_id', 'mr_line_id',
        compute="_compute_mr_line_ids",
        string="MR Lines"
    )
    purchase_sequence_type_id = fields.Many2one('purchase.sequence.type', string="Purchase Sequence Type")
    shipment = fields.Char(string='Shipment Date')
    backup_data_ref = fields.Char(string="Back Data Ref", tracking=True)

    @api.depends(
        'purchase_request_ids',
        'purchase_request_ids.name',
    )
    def _compute_purchase_request_names(self):
        for requisition in self:
            requisition.purchase_request_names = ', '.join(
                requisition.purchase_request_ids.mapped('name')
            )

    @api.depends(
        'purchase_request_ids',
        'purchase_request_ids.date',
        'purchase_request_ids.schedule_date',
    )
    def _compute_purchase_request_dates(self):
        for requisition in self:
            purchase_dates = []
            required_dates = []

            for request in requisition.purchase_request_ids:

                # Purchase Request Date
                if request.date:
                    purchase_dates.append(
                        request.date.strftime('%Y-%m-%d')
                    )

                # Purchase Request Schedule / Required Date
                if request.schedule_date:
                    required_dates.append(
                        request.schedule_date.strftime('%Y-%m-%d')
                    )

            requisition.purchase_request_dates = ', '.join(
                purchase_dates
            )

            requisition.pr_required_dates = ', '.join(
                required_dates
            )

    @api.depends('purchase_request_ids')
    def _compute_order_type(self):
        for rec in self:
            if rec.purchase_request_ids:
                rec.order_type = self.purchase_request_ids[0].order_type.id

    @api.onchange('purchase_request_ids')
    @api.depends('purchase_request_ids')
    def _compute_mr_line_ids(self):
        for rec in self:
            # gather all lines from linked MR records
            lines = rec.purchase_request_ids.mapped('mr_line_ids')
            rec.mr_line_ids = [(6, 0, lines.ids)]

    @api.depends('purchase_request_ids.request_type_ids')
    def _compute_request_type_id(self):
        for rec in self:
            types = rec.purchase_request_ids.mapped('request_type_ids')
            if types:
                rec.request_type_ids = ', '.join(types.mapped('name'))
            else:
                rec.request_type_ids = ''

    @api.depends('purchase_request_ids')
    def _compute_pr_request_line_ids(self):
        for rec in self:
            lines = rec.purchase_request_ids.mapped('request_line_ids')
            rec.pr_request_line_ids = [(6, 0, lines.ids)]

    @api.onchange('vendor_id')
    def _onchange_vendor_id(self):
        if self.vendor_id:
            self.code = self.vendor_id.code or ''

    @api.onchange('code')
    def _onchange_code(self):
        if self.code:
            vendor = self.env['res.partner'].search([('code', '=', self.code)], limit=1)
            self.vendor_id = vendor if vendor else False

    @api.depends('line_ids.product_qty', 'line_ids.price_unit', 'line_ids.tax_ids')
    def _compute_tax_amount_total(self):
        for rec in self:
            rec.total_tax = 0.0
            rec.untaxed_total = 0.0

            if rec.tax_type == 'tax':
                total_tax = 0.0
                total_untaxed = 0.0

                for line in rec.line_ids:
                    if not line.tax_ids:
                        # No taxes
                        total_untaxed += line.product_qty * line.price_unit
                        continue

                    # Check if taxes are included or excluded
                    price_include = any(tax.price_include for tax in line.tax_ids)

                    # Compute taxes using Odoo's standard method
                    tax_results = line.tax_ids.compute_all(
                        line.price_unit,
                        currency=rec.currency_id or rec.company_id.currency_id,
                        quantity=line.product_qty,
                        product=line.product_id,
                        partner=rec.vendor_id
                    )

                    # Extract totals from tax computation
                    total_untaxed += tax_results['total_excluded']
                    total_tax += tax_results['total_included'] - tax_results['total_excluded']

                rec.untaxed_total = total_untaxed
                rec.total_tax = total_tax

    @api.depends('purchase_request_ids.mi_ref')
    def _get_inquiry_no(self):
        for rec in self:
            if rec.purchase_request_ids:
                refs = [str(ref) for ref in rec.purchase_request_ids.mapped('mi_ref') if ref]
                rec.mi_ref = ", ".join(refs) if refs else False
            else:
                rec.mi_ref = False

    def _get_rate_date(self):
        """Get the date to use for currency conversion (quotation_date or today)."""
        self.ensure_one()
        return self.quotation_date or fields.Date.context_today(self)

    @api.depends('currency_id', 'company_id', 'quotation_date')
    def _compute_exchange_rate(self):
        """Compute the exchange rate from company currency to requisition currency."""
        for rec in self:
            if rec.currency_id and rec.company_id:
                rec.exchange_rate = rec.env['res.currency']._get_conversion_rate(
                    from_currency=rec.currency_id,
                    to_currency=rec.company_id.currency_id,
                    company=rec.company_id,
                    date=rec._get_rate_date(),
                )
            else:
                rec.exchange_rate = 1.0

    # @api.onchange('exchange_rate')
    # def _onchange_exchange_rate(self):
    #     """Validate and update currency rate when user changes it manually."""
    #     if (
    #             self.currency_id
    #             and self.company_id
    #             and self.currency_id != self.company_id.currency_id
    #     ):
    #         if self.exchange_rate <= 0:
    #             raise UserError(_("Exchange rate must be greater than zero."))
    #         self._update_currency_rate()
    #
    # def _update_currency_rate(self):
    #     """Update or create today's currency rate in res.currency.rate."""
    #     for rec in self:
    #         if (
    #                 rec.currency_id
    #                 and rec.company_id
    #                 and rec.currency_id != rec.company_id.currency_id
    #         ):
    #             rate_date = fields.Date.context_today(rec)
    #             currency_rate_obj = self.env['res.currency.rate'].search([
    #                 ('currency_id', '=', rec.currency_id.id),
    #                 ('name', '=', rate_date),
    #                 ('company_id', '=', rec.company_id.id),
    #             ], limit=1)
    #
    #             if currency_rate_obj:
    #                 currency_rate_obj.rate = 1 / rec.exchange_rate
    #             else:
    #                 self.env['res.currency.rate'].create({
    #                     'currency_id': rec.currency_id.id,
    #                     'rate': 1 / rec.exchange_rate,
    #                     'name': rate_date,
    #                     'company_id': rec.company_id.id,
    #                 })

    def name_get(self):
        result = []
        for rec in self:
            name = f"{rec.name}"
            if rec.purchase_request_ids:
                request_names = ', '.join(rec.purchase_request_ids.mapped('name'))
                name += f" ({request_names})"
            result.append((rec.id, name))
        return result

    @api.model
    def name_search(self, name='', args=None, operator='ilike', limit=100):
        args = args or []

        domain = []
        if name:
            domain = expression.OR([
                [('name', operator, name)],
                [('purchase_request_ids.name', operator, name)]
            ])

        domain = expression.AND([domain, args])

        records = self.search(domain, limit=limit)
        return records.name_get()

    def action_agreement_picked(self):
        name = self.env.context.get('name')
        if name:
            self.reason = name
        comparison_id = self.env.context.get('comparison')
        if not comparison_id or str(comparison_id).lower() == 'none':
            raise ValidationError(_('Please Refresh the Browser'))
        for line in self:
            # comparison = line.supplier_comparison_id
            comparison = self.env['purchase.supplier.comparison'].browse(int(comparison_id))
            # comparison = self.env['purchase.supplier.comparison'].browse(int(self._context.get('comparison_id')))
            # Assign picked agreement and update state
            comparison.picked_purchase_requisition_id = line.id
            comparison.picked_purchase_requisition_id.state = 'picked'
            comparison.reason = line.reason
            line.picked = True
            comparison.state = 'picked'

            # Update main fields
            comparison.trade_term_id = line.trade_term_id.id
            comparison.payment_term_id = line.payment_term_id.id
            comparison.supplier_mill_name = line.mill
            comparison.country_origin = line.country_id.id
            comparison.currency_id = line.currency_id.id
            comparison.shipment = line.shipment
            comparison.invoice_method = line.invoice_method.id
            comparison.price_validity = line.price_validity
            comparison.price_validity_text = line.price_validity_text
            comparison.quotation_date = line.quotation_date
            # Prepare and assign result lines
            data = comparison._prepare_result_lines()
            comparison.line_ids = data

            # Confirm picked requisition
            # comparison._confirm_picked_requisition()
            for request in line.purchase_request_ids:
                request.picked = True
            # ✅ Mark all *unpicked* purchase requisitions as done
            for requisition in comparison.purchase_requisition_ids:
                if requisition.id != comparison.picked_purchase_requisition_id.id:
                    requisition.state = 'done'

    def action_pick_up_wizard(self):
        # comparison_id = self.env.context.get("params", {}).get("resId")
        comparison_id = self._context.get('comparison_id')
        if not comparison_id:
            comparison_id = self.env.context.get("params", {}).get("resId")
        res = self.env['dialog.box.wizard'].open_dialog(
            message='Are You Sure to Pick Up?',
            action='self.env["purchase.requisition"].browse(%(val)s).with_context({"rollback": True,"comparison": %(comparison)d, "name": "%(name)s"}).action_agreement_picked()' % {
                'val': self.id,
                'comparison': comparison_id or 0,
                'name': self.name
            },
            title='Confirm request:',
            mode='cancel_confirm',
            confirm_text=True,
        )
        return res

    def _compute_has_po(self):
        for rec in self:
            rec.has_po = bool(
                self.env['purchase.order'].search_count([
                    ('requisition_id', '=', rec.id)
                ])
            )
            if rec.has_po:
                self.write({'state': 'quotation'})

    def action_picked(self):
        for rec in self:
            rec.state = 'picked'

    @api.onchange('purchase_request_ids')
    def _onchange_purchase_request_ids(self):
        if self.purchase_request_ids:
            # Optionally set order_type based on the first selected request
            self.order_type = self.purchase_request_ids[0].order_type.id

            # Clear existing lines
            self.line_ids = [(5, 0, 0)]

            line_vals = []
            for request in self.purchase_request_ids:
                # Get MR Dept's Analytic
                analytic_distributions = {}
                for mr in request.mr_ids:
                    if not mr.department_id.analytic_distribution:
                        continue
                    for analytic_id, percent in mr.department_id.analytic_distribution.items():
                        analytic_distributions[analytic_id] = (
                            analytic_distributions.get(analytic_id, 0.0) + percent
                        )
                for line in request.request_line_ids:
                    if line.qty > 0.0:
                        line_vals.append((0, 0, {
                            'product_code': line.product_code,
                            'product_id': line.product_id.id,
                            'product_description_variants': line.description,
                            'pr_qty': line.qty,
                            'product_qty': line.qty,
                            'product_uom_id': line.unit.id,
                            'price_unit': line.amount,
                            'purchase_request_id': request.id,
                            'analytic_distribution': analytic_distributions,
                            'remark' : line.remark,
                        }))

            self.line_ids = line_vals

    def unlink(self):
        raise AccessError("You are not allowed to delete records of this model.")

    @api.model_create_multi
    def create(self, vals):
        res = super().create(vals)
        for val in res:
            short_code = val.purchase_sequence_type_id.short_code
            val.name = get_dynamic_sequence(self, 'PA', short_code)
        return res

    def write(self, vals):
        res = super().write(vals)
        for rec in self:
            if rec.vendor_id and (not rec.code or rec.code != rec.vendor_id.code):
                rec.code = rec.vendor_id.code or ''
            elif rec.code and not rec.vendor_id:
                vendor = self.env['res.partner'].search([('code', '=', rec.code)], limit=1)
                rec.vendor_id = vendor if vendor else False
        return res

    # for report py3o
    # def get_pr(self):
    #     res = []
    #     for rec in self:
    #         pr_list = rec.purchase_request_ids.mapped('name')
    #         res.append(", ".join(pr_list) if pr_list else "")
    #     return res

    def get_pr(self):
        for rec in self:
            pr_list = rec.purchase_request_ids.mapped('name')
            return ", ".join(pr_list) if pr_list else ""

    def get_print_time(self):
        utc_now = datetime.utcnow()
        real_time = utc_now + timedelta(hours=6, minutes=30)
        return real_time.strftime("%H:%M:%S")


class PurchaseRequisitionLine(models.Model):
    _inherit = 'purchase.requisition.line'

    purchase_inquiry_id = fields.Many2one('purchase.inquiry', string="Purchase Inquiry")
    product_code = fields.Char(string="Stock Code", store=True)
    purchase_request_id = fields.Many2one('purchase.request')
    pr_qty = fields.Float(string="PR Quantity", store=True, digits="Product Unit of Measure")
    tax_ids = fields.Many2many('account.tax', string="Taxes", compute='_compute_tax_ids', store=True, readonly=False,
                               domain="[('type_tax_use', '=', 'purchase')]")
    tax_amt = fields.Float(string="Tax Amount", store=True)
    subtotal_with_tax = fields.Float(string="Subtotal With Tax", store=True, compute='_compute_subtotal_with_tax')
    base_uom = fields.Char('Base UOM', store=True)
    qty_ordered = fields.Float(compute='_compute_ordered_qty', string='Ordered', digits="Product Unit of Measure")

    @api.depends('requisition_id.purchase_ids.state')
    def _compute_ordered_qty(self):
        line_found = defaultdict(set)
        for line in self:
            total = 0.0
            for po in line.requisition_id.purchase_ids.filtered(
                    lambda purchase_order: purchase_order.state in ['purchase', 'done']):
                for po_line in po.order_line.filtered(lambda order_line: order_line.product_id == line.product_id):
                    if po_line.product_uom != line.product_uom_id:
                        total += po_line.product_uom._compute_quantity(po_line.product_qty, line.product_uom_id, rounding_method='HALF-UP')
                    else:
                        total += po_line.product_qty
            if line.product_id not in line_found[line.requisition_id]:
                line.qty_ordered = total
                line_found[line.requisition_id].add(line.product_id)
            else:
                line.qty_ordered = 0

    @api.depends('requisition_id.tax_type')
    def _compute_tax_ids(self):
        for rec in self:
            rec.tax_ids = rec.product_id.supplier_taxes_id if rec.requisition_id.tax_type == 'tax' else None

    def action_picked(self):
        requisition_id = self.env.context.get('requisition_id')
        supplier_comparison_id = self.env.context.get('parent_id')
        if supplier_comparison_id and requisition_id:
            supplier_comparison_id = self.env['purchase.supplier.comparison'].sudo().browse(supplier_comparison_id)
            requisition_id = self.env['purchase.requisition'].sudo().browse(requisition_id)
            requisition_id.action_picked()
            supplier_comparison_id.picked_purchase_requisition_id = requisition_id.id
            return supplier_comparison_id.action_picked()

    @api.constrains('product_qty', 'pr_qty', 'product_uom_id')
    def _check_quantity_validation(self):
        for line in self:
            # Get the UOM from the related purchase request line
            pr_uom = line.purchase_request_id.request_line_ids.filtered(
                lambda l: l.product_id == line.product_id
            ).mapped('unit')[:1] if line.purchase_request_id else False

            # Check if UOMs match
            if pr_uom and line.product_uom_id == pr_uom:
                if line.product_qty > line.pr_qty:
                    raise ValidationError(
                        "Quantity cannot be greater than PR Quantity.\n"
                        f"Product: {line.product_id.display_name}\n"
                        f"Qty: {line.product_qty}, PR Qty: {line.pr_qty}"
                    )

    @api.depends('product_qty', 'price_unit', 'tax_ids')
    def _compute_subtotal_with_tax(self):
        for rec in self:
            if all(tax.price_include_override == 'tax_excluded' for tax in rec.mapped('tax_ids')):
                rec.subtotal_with_tax = rec.tax_amt + (rec.product_qty * rec.price_unit)
            else:
                rec.subtotal_with_tax = rec.product_qty * rec.price_unit

    @api.onchange('product_qty', 'price_unit', 'tax_ids')
    def _onchange_tax_computation(self):
        """Update tax amount when quantity, price, or taxes change"""
        if self.tax_ids:
            tax_results = self.tax_ids.compute_all(
                self.price_unit,
                currency=self.requisition_id.currency_id or self.company_id.currency_id,
                quantity=self.product_qty,
                product=self.product_id,
                partner=self.requisition_id.vendor_id
            )
            # You can store this in a tax_amt field if you have one
            self.tax_amt = tax_results['total_included'] - tax_results['total_excluded']
