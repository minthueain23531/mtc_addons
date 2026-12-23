from odoo import api, fields, models
from odoo.tools.float_utils import float_is_zero


class PurchaseOrder(models.Model):
    _inherit = 'purchase.order'

    is_all_packing_billed = fields.Boolean('Packing Billed?', compute='_compute_is_all_packing_billed')
    is_have_packings = fields.Boolean('Is have Packings?', compute='_compute_is_have_packings')
    has_service_to_invoice = fields.Boolean(compute='compute_has_service_to_invoice')
    is_subcontracting = fields.Boolean(compute="_compute_is_subcontracting")

    @api.depends('state', 'order_line.qty_to_invoice')
    def compute_has_service_to_invoice(self):
        precision = self.env['decimal.precision'].precision_get('Product Unit of Measure')
        for order in self:
            invoice_status = 'no'
            if order.state in ('purchase', 'done'):

                if any(
                    not float_is_zero(line.qty_to_invoice, precision_digits=precision)
                    for line in order.order_line.filtered(lambda l: not l.display_type and l.product_id.type == 'service')
                ):
                    invoice_status = 'to invoice'
                elif (
                    all(
                        float_is_zero(line.qty_to_invoice, precision_digits=precision)
                        for line in order.order_line.filtered(lambda l: not l.display_type and l.product_id.type == 'service')
                    )
                    and order.invoice_ids
                ):
                    invoice_status = 'invoiced'
                else:
                    invoice_status = 'no'
            order.has_service_to_invoice = invoice_status in ['to invoice']


    def _compute_is_have_packings(self):
        for rec in self:
            packing_done = self.env['packing.lists'].search_count([
                ('purchase_order_id', '=', rec.id),
                ('state', '=', 'done')
            ])
            rec.is_have_packings = packing_done > 0

    @api.depends('order_line.qty_to_invoice')
    def _compute_is_all_packing_billed(self):
        for rec in self:
            # qty_to_invoice = sum(rec.order_line.mapped('qty_to_invoice'))
            to_invoice_lines = rec.order_line.filtered(lambda x: x.qty_to_invoice > 0.0)
            # rec.is_all_packing_billed = False if qty_to_invoice > 0 else True
            rec.is_all_packing_billed = False if to_invoice_lines else True

    @api.depends('order_line.product_id')
    def _compute_is_subcontracting(self):
        bom_obj = self.env['mrp.bom']
        for rec in self:
            products = rec.order_line.mapped('product_id')
            product_ids = products.ids
            template_ids = products.mapped('product_tmpl_id').ids

            subcontract_boms = bom_obj.search([
                ('type', '=', 'subcontract'),
                '|',
                ('product_id', 'in', product_ids),
                ('product_tmpl_id', 'in', template_ids),
            ])

            rec.is_subcontracting = bool(subcontract_boms)

    def action_open_purchase_packing_list(self):
        self.ensure_one()
        if not self.is_have_packings and self.has_service_to_invoice:
            return self.action_create_invoice()
        return {
            'type': 'ir.actions.act_window',
            'name': 'Create Bill',
            'res_model': 'purchase.packing.list.wizard',
            'view_mode': 'form',
            'view_type': 'form',
            'target': 'new',
            'context': {
                'default_purchase_order_id': self.id,
            }
        }

