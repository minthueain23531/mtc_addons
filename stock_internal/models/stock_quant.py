from odoo import models, fields, api
from odoo.exceptions import ValidationError


class StockQuant(models.Model):
    _inherit = 'stock.quant'

    current_cost = fields.Float('Current Cost', related='product_id.standard_price')
    submit_cost = fields.Float('Submit Cost')
    approve_cost = fields.Float('Approve Cost')
    approve_state = fields.Selection([('draft', 'Draft'), ('approve', 'Approve')], string='Approve Status', default='draft')
    product_code = fields.Char('Product Code', related='product_id.code')
    total_meter = fields.Float(
        string="Total Meter",
        related="lot_id.total_meter",
        digits="Product Unit of Measure",
        readonly=True,
    )

    meter_pr_mt = fields.Float(
        string="Meter/MT",
        related="lot_id.meter_pr_mt",
        digits="Product Unit of Measure",
        readonly=True,
    )

    total_ft = fields.Float(
        string="Total Ft",
        related="lot_id.total_ft",
        digits="Product Unit of Measure",
        readonly=True,
    )

    ft_per_mt = fields.Float(
        string="Ft/MT",
        related="lot_id.ft_per_mt",
        digits="Product Unit of Measure",
        readonly=True,
    )
    # allow_uom_qty = fields.Char('Secondary On Hand', compute='compute_allow_uom_balance')

    # @api.depends('quantity')
    # def compute_allow_uom_balance(self):
    #     for rec in self:
    #         result = ''
    #         qty = rec.quantity
    #         allow_uom_ids = rec.product_id.allow_uom_ids
    #         if allow_uom_ids:
    #             allow_uom_ids -= rec.product_id.uom_id
    #
    #         if allow_uom_ids:
    #             for i in allow_uom_ids:
    #                 convert_qty = i._compute_quantity(qty, rec.product_uom_id)
    #                 result += str(convert_qty) + ' ' + str(i.name) + ' / '
    #         rec.allow_uom_qty = result

    def action_approve_inventory(self):
        for rec in self:
            rec.write({'approve_state': 'approve'})

    @api.model
    def _get_inventory_fields_write(self):
        res = super(StockQuant, self)._get_inventory_fields_write()
        res.append('current_cost')
        res.append('submit_cost')
        res.append('approve_cost')
        res.append('approve_state')
        # res.append('allow_uom_qty')
        return res

    def _get_inventory_move_values(self, qty=None, location_id=None, location_dest_id=None, package_id=False, package_dest_id=False):
        res = super(StockQuant, self)._get_inventory_move_values(qty=qty, location_id=location_id, location_dest_id=location_dest_id, package_id=package_id, package_dest_id=package_dest_id)
        if res:
            # Carry value From Quant to Stock Move
            res.update({'custom_unit_cost': self.approve_cost})
        return res

    def action_apply_inventory(self):
        if self.filtered(lambda x: x.approve_state != 'approve'):
            raise ValidationError('An item need to approve. Please Check ')
        res = super(StockQuant, self).action_apply_inventory()
        for rec in self:
            rec.approve_state = 'draft'
        return res
