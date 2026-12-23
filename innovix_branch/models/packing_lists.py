from odoo import models, fields, api, _

class PackingLists(models.Model):
    _inherit = "packing.lists"

    res_branch_id = fields.Many2one('res.branch',string='Branch')

    def action_generate_confirm(self):
        self.ensure_one()
        if self.type == 'receipt':
            # Receipt generation must not create a backorder in this branch flow.
            self.write({'skip_backorder': True})
        res = super().action_generate_confirm()
        if res and isinstance(res, dict) and res.get('res_model') == 'stock.picking':
            picking = self.env['stock.picking'].browse(res.get('res_id'))
            if picking.exists() and self.res_branch_id:
                picking.res_branch_id = self.res_branch_id.id

        return res
