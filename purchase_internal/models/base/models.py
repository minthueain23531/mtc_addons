from odoo import models, fields, api, _

class PurchaseOrder(models.Model):
    _inherit = 'purchase.order'

    stock_move_count = fields.Integer(
        string="Stock Moves Count",
        compute='_compute_stock_move_count',
        store=True
    )

    @api.depends('order_line.move_ids')
    def _compute_stock_move_count(self):
        for order in self:
            moves = self.env['stock.move'].search([('purchase_line_id.order_id', '=', order.id)])
            order.stock_move_count = len(moves)

    def action_view_stock_moves(self):
        """Navigate to the related Stock Moves."""
        self.ensure_one()
        stock_moves = self.env['stock.move'].search([('purchase_line_id.order_id', '=', self.id)])
        result = self.env["ir.actions.actions"]._for_xml_id('stock.stock_move_action')

        result['context'] = {
            'default_partner_id': self.partner_id.id if self.partner_id else False,
            'default_origin': self.name,
        }

        if not stock_moves or len(stock_moves) > 1:
            result['domain'] = [('id', 'in', stock_moves.ids)]
            result['view_mode'] = 'list,form'
        elif len(stock_moves) == 1:
            form_view = self.env.ref('stock.view_move_form', False)
            result['views'] = [(form_view.id, 'form')] + [
                (state, view) for state, view in result.get('views', []) if view != 'form'
            ]
            result['res_id'] = stock_moves.id

        return result
