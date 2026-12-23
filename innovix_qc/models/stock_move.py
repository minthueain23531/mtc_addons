from odoo import api, fields, models, _
from collections import defaultdict
from odoo.exceptions import ValidationError


class StockMove(models.Model):
    _inherit = "stock.move"

    @api.depends('product_id')
    @api.depends_context('qc_stock_move_product_name')
    def _compute_display_name(self):
        super()._compute_display_name()
        if self.env.context.get('qc_stock_move_product_name'):
            for move in self:
                move.display_name = move.product_id.name or move.display_name

    # def _create_quality_checks(self):
    #     res = super()._create_quality_checks()
    #     for rec in self:
    #         view_ids = rec.picking_id.check_ids.filtered(lambda x: x.point_id.is_view and x.quality_state == 'none')
    #         for view in view_ids:
    #             view.quality_state = 'pass'
    #     return res

    def _create_custom_quality_checks(self):
        inspection_type = self._context.get('inspection_type')
        quality_check_step = self._context.get('quality_check_step')
        checks = self.env['quality.check']
        if inspection_type and quality_check_step:
            # Groupby move by picking. Use it in order to generate missing quality checks.
            pick_moves = defaultdict(lambda: self.env['stock.move'])
            for move in self:
                if move.picking_id and not move.scrapped:
                    pick_moves[move.picking_id] |= move
            check_vals_list = []
            for picking, moves in pick_moves.items():
                # Quality checks by product
                quality_points_domain = self.env['quality.point'].with_context(inspection_type=inspection_type)._get_domain(moves.product_id, picking.picking_type_id, measure_on='product')
                quality_points = self.env['quality.point'].sudo().search(quality_points_domain)
                if not quality_points:
                    continue
                picking_check_vals_list = quality_points._get_checks_values(moves.product_id, picking.company_id.id, existing_checks=False)
                for check_value in picking_check_vals_list:
                    check_value.update({
                        'picking_id': picking.id,
                        'quality_check_step': quality_check_step,
                    })
                check_vals_list += picking_check_vals_list
            if not check_vals_list:
                raise ValidationError('Nothing Left to Generate.')
            checks += self.env['quality.check'].sudo().create(check_vals_list)
            return checks

        else:
            raise ValidationError("Required Datas")
