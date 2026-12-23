from odoo import api, fields, models
from odoo.exceptions import UserError
from odoo.tools.float_utils import float_compare


class ReturnPicking(models.TransientModel):
    _inherit = 'stock.return.picking'

    hide_exchange_btn = fields.Boolean(compute='_compute_hide_exchange_btn')

    @api.depends('picking_id.state', 'picking_id.picking_type_id.code')
    def _compute_hide_exchange_btn(self):
        for rec in self:
            rec.hide_exchange_btn = (
                    rec.picking_id
                    and rec.picking_id.state == 'done'
                    and rec.picking_id.picking_type_id.code == 'incoming'
            )

    def _prepare_stock_return_picking_line_vals_from_move(self, stock_move):
        res = super()._prepare_stock_return_picking_line_vals_from_move(stock_move)
        res['doc_uom'] = stock_move.product_uom.id
        return res

    def _create_return(self):
        product_info_dict = {}
        for original_move in self.picking_id.mapped('move_ids_without_package'):
            product_id = original_move.product_id.id
            product_info_dict[product_id] = (
                    product_info_dict.get(product_id, 0) + original_move.base_qty
            )

        returned_moves = self.env['stock.picking'].search([('return_id', '=', self.picking_id.id),('state', '!=', 'cancel')]).mapped('move_ids_without_package')
        for return_move in self.product_return_moves:
            qty = return_move.quantity
            if not return_move.doc_uom == return_move.uom_id:
                qty = return_move.doc_uom._compute_quantity(qty, return_move.uom_id, rounding_method='HALF-UP')
            filtered_moves = returned_moves.filtered(lambda move: move.product_id.id == return_move.product_id.id)
            demand_qty = 0
            base_qty = 0
            for fm in filtered_moves:
                if fm.picking_id.state != 'done':
                    demand_qty += fm.product_uom._compute_quantity(fm.product_uom_qty, fm.product_id.uom_id, rounding_method='HALF-UP')
                else:
                    base_qty += fm.base_qty

            total_return_qty = demand_qty+ base_qty + qty if filtered_moves else qty
            if float_compare(
                    total_return_qty,
                    product_info_dict.get(return_move.product_id.id, 0.0),
                    precision_rounding=0.0001
            ) > 0:
                raise UserError('Returned Quantity Exceeded Original Quantity')
        return super(ReturnPicking, self)._create_return()


class ReturnPickingLine(models.TransientModel):
    _inherit = 'stock.return.picking.line'

    product_uom_category_id = fields.Many2one('uom.category', string='Product Category', related='product_id.uom_id.category_id')
    allow_uom_ids = fields.Many2many('uom.uom', string='Allow UoM', related='product_id.allow_uom_ids')
    doc_uom = fields.Many2one('uom.uom', string='Unit of Measure')


    def _prepare_move_default_values(self, new_picking):
        res = super(ReturnPickingLine, self)._prepare_move_default_values(new_picking)
        res.update({
            'product_uom': self.doc_uom.id,
            'quantity': self.quantity,
            'packing_lists_line_id': self.move_id.packing_lists_line_id.id,
        })
        return res

    def action_create_exchanges(self):
        """ Create a return for the active picking, then create a return of
        the return for the exchange picking and open it."""
        action = self.action_create_returns()

        proc_list = []
        for line in self.product_return_moves:
            if not line.move_id:
                continue
            proc_values = self._get_proc_values(line)
            proc_list.append(self.env["procurement.group"].Procurement(
                line.product_id, line.quantity, line.doc_uom,
                line.move_id.location_dest_id or self.picking_id.location_dest_id,
                line.product_id.display_name, self.picking_id.origin, self.picking_id.company_id,
                proc_values,
            ))
        if proc_list:
            self.env['procurement.group'].run(proc_list)
        return action
