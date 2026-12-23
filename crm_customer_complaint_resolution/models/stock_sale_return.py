from odoo import models, fields, api, _

class StockSaleReturn(models.Model):
    _inherit = 'stock.sale.return'


    complaint_id = fields.Many2one(
        'customer.complaint',
        string='Customer Complaint No.',
        copy=False,required=True
    )

    def _prepare_complaint_return_lines(self, complaint):
        return [
            (0, 0, {
                'picking_id': line.picking_id.id,
                'product_id': line.product_id.id,
                'product_code': line.product_code,
                'description': line.product_description,
                'quantity': line.qty,
                'product_uom_category_id': line.product_uom_category_id.id,
                'uom_id': line.product_uom.id,
                'return_qty': line.quantity,
                'base_uom_name': line.base_uom_name,
                'base_qty': line.base_qty,
                'ground_qty': line.ground_qty,
                'cost': line.unit_price,
                'effective_date': line.effective_date,
                'ref_stock_move_id': line.ref_stock_move_id.id,
                'lot_id': line.lot_id.id,
                'remark': line.remark,
            })
            for line in complaint.line_ids
        ]

    @api.onchange('complaint_id')
    def _onchange_complaint_id(self):
        for record in self:
            complaint = record.complaint_id

            if not complaint:
                record.so_id = False
                record.picking_ids = [(5, 0, 0)]
                record.remark = False
                record.return_line_ids = [(5, 0, 0)]
                continue

            record.so_id = complaint.sale_order_id
            record.picking_ids = [(6, 0, complaint.picking_ids.ids)]
            record.remark = complaint.remark

            record.return_line_ids = (
                    [(5, 0, 0)]
                    + record._prepare_complaint_return_lines(complaint)
            )

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            complaint_id = vals.get('complaint_id')

            if not complaint_id:
                continue

            complaint = self.env['customer.complaint'].browse(complaint_id)

            vals.setdefault('so_id', complaint.sale_order_id.id)
            vals.setdefault(
                'picking_ids',
                [(6, 0, complaint.picking_ids.ids)],
            )
            vals.setdefault('remark', complaint.remark)

            if not vals.get('return_line_ids'):
                vals['return_line_ids'] = (
                    self._prepare_complaint_return_lines(complaint)
                )

        return super().create(vals_list)

    def write(self, vals):
        if 'complaint_id' in vals:
            complaint_id = vals.get('complaint_id')

            if complaint_id:
                complaint = self.env['customer.complaint'].browse(
                    complaint_id
                )

                vals = dict(vals)
                vals.setdefault('so_id', complaint.sale_order_id.id)
                vals.setdefault(
                    'picking_ids',
                    [(6, 0, complaint.picking_ids.ids)],
                )
                vals.setdefault('remark', complaint.remark)

                vals['return_line_ids'] = (
                        [(5, 0, 0)]
                        + self._prepare_complaint_return_lines(complaint)
                )
            else:
                vals = dict(vals)
                vals.setdefault('so_id', False)
                vals.setdefault('picking_ids', [(5, 0, 0)])
                vals.setdefault('remark', False)
                vals['return_line_ids'] = [(5, 0, 0)]

        return super().write(vals)