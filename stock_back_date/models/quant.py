from odoo import api, fields, models


class StockQuant(models.Model):
    _inherit = 'stock.quant'

    back_date = fields.Datetime(string='Effective Date', copy=False)

    @api.onchange('inventory_date')
    def _onchange_inventory_date_set_back_date(self):
        if self.inventory_date:
            self.back_date = self.inventory_date

    @api.model
    def _get_inventory_fields_write(self):
        res = super(StockQuant, self)._get_inventory_fields_write()
        if 'back_date' not in res:
            res.append('back_date')
        return res

    def _get_inventory_move_values(
        self, qty=None, location_id=None, location_dest_id=None,
        package_id=False, package_dest_id=False,
    ):
        res = super()._get_inventory_move_values(
            qty=qty,
            location_id=location_id,
            location_dest_id=location_dest_id,
            package_id=package_id,
            package_dest_id=package_dest_id,
        )
        if self.back_date:
            res['back_date'] = self.back_date
        return res

    def action_apply_inventory(self):
        for rec in self:
            if rec.back_date:
                rec.inventory_date = rec.back_date.date()
        return super().action_apply_inventory()
