from odoo import models, fields, api


class UoM(models.Model):
    _inherit = 'uom.uom'
    _description = 'Product Unit of Measure'
    _rec_name = 'display_name'

    display_name = fields.Char('Display Name', required=True, translate=True, readonly=False, store=True)
    ratio = fields.Float('Combined Ratio', compute='_compute_ratio', inverse='_set_ratio', store=True)

    def name_get(self):
        result = []
        for record in self:
            # Show both name and display_name
            name = f"{record.display_name}" if record.display_name else record.name
            result.append((record.id, name))
        return result

    @api.model
    def name_search(self, name='', args=None, operator='ilike', limit=100):
        args = args or []
        domain = []
        if name:
            domain = ['|', ('name', operator, name), ('display_name', operator, name)]
        records = self.search(domain + args, limit=limit)
        return records.name_get()
