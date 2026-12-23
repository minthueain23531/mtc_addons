from odoo import api, fields, models


class QualityAlert(models.Model):
    _inherit = 'quality.alert'

    picking_product_tmpl_ids = fields.Many2many(
        'product.template',
        compute='_compute_picking_product_tmpl_ids',
        string='Picking Product Templates',
    )

    @api.depends(
        'picking_id',
        'picking_id.move_ids.product_id.product_tmpl_id',
        'picking_id.move_ids_without_package.product_id.product_tmpl_id',
        'picking_id.move_line_ids.product_id.product_tmpl_id',
    )
    def _compute_picking_product_tmpl_ids(self):
        for alert in self:
            alert.picking_product_tmpl_ids = alert._get_picking_product_templates()

    def _get_picking_product_templates(self):
        self.ensure_one()
        picking = self.picking_id
        if not picking:
            return self.env['product.template']
        products = picking.move_ids.product_id
        products |= picking.move_ids_without_package.product_id
        products |= picking.move_line_ids.product_id
        return products.product_tmpl_id

    @api.onchange('picking_id')
    def _onchange_picking_id_filter_product_tmpl(self):
        for alert in self:
            picking_product_templates = alert._get_picking_product_templates()
            if (
                alert.picking_id
                and alert.product_tmpl_id
                and alert.product_tmpl_id not in picking_product_templates
            ):
                alert.product_tmpl_id = False
