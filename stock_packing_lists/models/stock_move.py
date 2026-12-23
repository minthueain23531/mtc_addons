from odoo import models, fields, api, _


class StockMove(models.Model):
    _inherit = "stock.move"

    packing_lists_line_id = fields.Many2one('packing.lists.line', string="Packing Lists Line Id")
    pack_lot_name = fields.Char('Pack Lot Name')
    pack_lot_ids = fields.Many2many('stock.lot', string="Packing Lists Lot Ids")
    is_inventory_uom = fields.Boolean('Is Inventory Uom', compute='_compute_is_inventory_uom')
    car_no = fields.Char('Car No.')
    hide_sale_qty_uom = fields.Boolean(
        compute='_compute_hide_sale_qty_uom'
    )

    @api.depends(
        'product_id.product_tmpl_id',
        'product_id.product_tmpl_id.inventory_uom_id',
        'product_id.product_tmpl_id.inventory_uom_id.is_ton_only'
    )
    def _compute_hide_sale_qty_uom(self):
        for line in self:
            line.hide_sale_qty_uom = bool(
                line.product_id.product_tmpl_id
                and line.product_id.product_tmpl_id.inventory_uom_id
                and line.product_id.product_tmpl_id.inventory_uom_id.is_ton_only
            )

    def _compute_is_inventory_uom(self):
        for rec in self:
            rec.is_inventory_uom = True if rec.product_id.inventory_uom_id else False

    def _action_confirm(self, merge=True, merge_into=False):
        self.set_lot_from_pack_lot()

        if self.picking_id and 'Return of' in (self.picking_id.origin or ''):
            merge = False

        res = super()._action_confirm(merge=merge, merge_into=merge_into)
        if res:
            for move in res:
                if move.picking_id and move.picking_id.picking_type_id.code in ['incoming']:
                    if move.packing_lists_line_id.lot_line and move.move_line_ids:
                        if move.packing_lists_line_id.lot_line[0].lot:
                            move.move_line_ids.unlink()

                            for lot in move.packing_lists_line_id.lot_line:
                                line = lot.line_id
                                convert_qty = line.uom_id._compute_quantity(lot.quantity, line.product_id.inventory_uom_id, rounding_method='HALF-UP') if line.product_id.inventory_uom_id else lot.quantity
                                convert_uom_id = line.product_id.inventory_uom_id if line.product_id.inventory_uom_id else line.uom_id

                                move.write({
                                        'move_line_ids': [(0, 0, {
                                            'product_id': lot.product_id.id,
                                            'quantity': convert_qty,
                                            'product_uom_id': convert_uom_id and convert_uom_id.id or False,
                                            'lot_name': lot.lot,
                                            'picking_id': move.picking_id.id,
                                        })]
                                    })
        return res

    def set_lot_from_pack_lot(self):
        for move in self:
            if move.picking_id and move.picking_id.picking_type_id.code in ['outgoing']:
                move_lines = []
                for lot in move.packing_lists_line_id.lot_line:
                    line = lot.line_id
                    convert_qty = line.uom_id._compute_quantity(lot.quantity, line.product_id.inventory_uom_id, rounding_method='HALF-UP') if line.product_id.inventory_uom_id else lot.quantity
                    convert_uom_id = line.product_id.inventory_uom_id if line.product_id.inventory_uom_id else line.uom_id
                    move_lines.append((0, 0, {
                        'quantity': convert_qty,
                        'quant_id': lot.quant_id.id,
                        'lot_id': lot.quant_id.lot_id.id,
                        'picking_id': move.picking_id.id,
                        'product_uom_id': convert_uom_id and convert_uom_id.id or False,
                    }))
                if move_lines:
                    move.write({'move_line_ids': move_lines})
