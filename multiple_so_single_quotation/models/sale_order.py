from odoo import api, fields, models, _
from odoo.exceptions import UserError, ValidationError


class SaleOrder(models.Model):
    _inherit = 'sale.order'

    parent_sale_order_id = fields.Many2one('sale.order', string='Parent Sale Order')
    sale_order_ids = fields.One2many('sale.order', 'parent_sale_order_id', string='Sales Order')
    sale_order_count = fields.Integer(compute="_compute_sale_order_ids")
    is_fully_ordered = fields.Boolean(
        string="Fully Ordered",
        compute="_compute_is_fully_ordered",
        store=True
    )
    order_state = fields.Selection([('none', 'None'), ('quotation', 'Quotation'), ('order', 'Order')], compute='_compute_order_state')
    is_quotation_approve = fields.Boolean('Quotation Approve?')
    is_confirm = fields.Boolean('Confirm?', default=False)
    is_create_sale_order = fields.Boolean('Create Sale Order?', default=False)

    def action_approve_sale_order(self):
        self.is_confirm = True

    # def write(self, vals):
    #     if self.is_confirm and 'order_line' in vals:
    #         raise ValidationError(
    #             _("You cannot modify order lines after confirmation.")
    #         )
    #     return super().write(vals)

    def action_quotation_approve(self):
        self.write({'is_quotation_approve': True})

    def _compute_order_state(self):
        for rec in self:
            if not rec.parent_sale_order_id:
                rec.order_state = 'order' if len(rec.sale_order_ids) > 0 else 'quotation'
            elif rec.parent_sale_order_id:
                rec.order_state = 'none'


    @api.depends('order_line.product_uom_qty', 'sale_order_ids.order_line.product_uom_qty', 'sale_order_ids.state')
    def _compute_is_fully_ordered(self):
        for rec in self:
            # Gather existing ordered quantities from related sale orders
            existing_sale_order_lines = (
                rec.sale_order_ids.filtered(lambda order: order.state != 'cancel')
                .mapped('order_line')
            )
            existing_product_qty_dict = {}
            for line in existing_sale_order_lines:
                existing_product_qty_dict[line.product_id.id] = (
                    existing_product_qty_dict.get(line.product_id.id, 0) + line.product_uom_qty
                )

            fully_ordered = True
            for ol in rec.order_line:
                already_ordered_qty = existing_product_qty_dict.get(ol.product_id.id, 0)
                remaining_qty = ol.product_uom_qty - already_ordered_qty
                if remaining_qty > 0:
                    fully_ordered = False
                    break

            rec.is_fully_ordered = fully_ordered



    @api.depends('sale_order_ids')
    def _compute_sale_order_ids(self):
        for rec in self:
            rec.sale_order_count = len(rec.sale_order_ids)

    def _check_customer_approval(self):
        """ Check if the customer is in 'approved' state """
        if self.partner_id and self.partner_id.state != 'approved':
            raise ValidationError("You cannot create a sale order because the customer is not approved.")

    def action_create_sale_order(self):
        for rec in self:
            partner = self.env['res.partner'].browse(rec.partner_id.id)
            if partner and partner.state != 'approved':
                raise ValidationError("You cannot create a sale order because the customer is need to be approved.")

        for rec in self:
            if not rec.order_type:
                raise UserError(_("Order Type is required to create a Sale Order."))
            if not rec.order_line.mapped('product_uom_qty'):
                raise UserError(_("Order Qty is required to create a Sale Order."))

            order_type = self.env['order.type'].browse(rec.order_type.id)
            if not order_type.exists():
                raise UserError(_("Invalid Order Type."))

            existing_sale_order_lines = (rec.sale_order_ids.filtered(lambda order: order.state != 'cancel')
                                         .mapped('order_line'))
            existing_product_qty_dict = {}
            for line in existing_sale_order_lines:
                existing_product_qty_dict[line.product_id.id] = (
                        existing_product_qty_dict.get(line.product_id.id, 0) + line.product_uom_qty
                )
            original_lines = rec.order_line
            product_to_exclude = []
            product_to_order = []
            for ol in original_lines:
                product_to_order.append(ol.product_id.id)
                qty = existing_product_qty_dict.get(ol.product_id.id, 0)
                if qty >= ol.product_uom_qty:
                    product_to_exclude.append(ol.product_id.id)
            final_product_to_order = list(set(product_to_order) - set(product_to_exclude))

            if len(final_product_to_order) == 0:
                raise UserError(_("Order Quantity Exceeded"))
            company_id = self.env.company.id
            sequence_code = f'sale.order.{order_type.sale_short_code}.{company_id}'

            # Search for an existing sequence
            sequence = self.env['ir.sequence'].search([
                ('code', '=', sequence_code),
                ('company_id', '=', company_id)
            ], limit=1)

            if not sequence:
                sequence = self.env['ir.sequence'].sudo().create({
                    'name': f'Sale Order {order_type.sale_short_code} Sequence for Company {company_id}',
                    'code': sequence_code,
                    'prefix': f'{order_type.sale_short_code}/',
                    'padding': 6,
                    'number_increment': 1,
                    'company_id': company_id,
                })

            new_order_name = sequence.next_by_code(sequence_code)
            # Copy sale order without lines first
            new_order_vals = rec.copy_data({
                'name': new_order_name,
                'parent_sale_order_id': rec.id,
                'commitment_date': rec.commitment_date,
                'client_order_ref': rec.client_order_ref,
                'order_line': [],
            })[0]

            new_so = self.env['sale.order'].create(new_order_vals)

            # Copy only lines in final_product_to_order
            for ol in rec.order_line:
                already_ordered_qty = existing_product_qty_dict.get(ol.product_id.id, 0)
                remaining_qty = ol.product_uom_qty - already_ordered_qty

                if remaining_qty > 0:
                    ol.copy({
                        'order_id': new_so.id,
                        'product_uom_qty': remaining_qty,  # ✅ set leftover qty
                    })

            if rec.stock_reserve_ids:
                new_so.stock_reserve_ids = [(6, 0, rec.stock_reserve_ids.ids)]
            # Confirm new sale order
            new_so.action_confirm()
            # new_so.parent_sale_order_id = rec.id  # Link new SO to parent
            new_so.is_create_sale_order=True
            return {
                'type': 'ir.actions.act_window',
                'view_mode': 'form',
                'res_model': 'sale.order',
                'name': _('Create Sale Order'),
                'res_id': new_so.id,
            }

    def action_open_sale_orders(self):
        return {
            "name": f"{self.display_name} Quotation of  Sale Orders",
            "type": "ir.actions.act_window",
            "res_model": "sale.order",
            "view_mode": "list,form",
            "domain": [('id', '=', self.sale_order_ids.ids)]
        }

    # @api.model_create_multi
    # def create(self, vals_list):
    #     """Create sale order with custom sequence based on order type and company."""
    #     for vals in vals_list:
    #         if vals.get('name', _("New")) == _("New"):
    #             seq_date = fields.Datetime.context_timestamp(
    #                 self, fields.Datetime.to_datetime(vals['date_order'])
    #             ) if 'date_order' in vals else None
    #             # partner = self.env['res.partner'].browse(vals.get('partner_id'))
    #             # if partner and partner.state != 'approved':
    #             #     vals['name'] = _("New")
    #             # else:
    #             vals['name'] = self.env['ir.sequence'].with_company(vals.get('company_id')).next_by_code(
    #                     'sale.order.quotation', sequence_date=seq_date) or _("New")
    #     return super(models.Model, self).create(vals_list)



class SaleOrderSequence(models.Model):
    _inherit = 'ir.sequence'

    @api.model
    def _create_sequence_for_order_type(self, sale_short_code, company_id):
        """This function is to create a sequence for a specific company"""
        seq_code = f'sale.order.{sale_short_code}.{company_id}'
        if not self.search([('code', '=', seq_code), ('company_id', '=', company_id)]):
            self.create({
                'name': f'Sale Order {sale_short_code} Sequence for Company {company_id}',
                'code': seq_code,
                'implementation': 'no_gap',
                'prefix': f'{sale_short_code}/{company_id}/',
                'padding': 6,
                'number_increment': 1,
                'company_id': company_id,
            })
