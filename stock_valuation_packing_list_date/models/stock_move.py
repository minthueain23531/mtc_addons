from odoo import models

class StockMove(models.Model):
    _inherit = 'stock.move'

    def _get_currency_convert_date(self):
        self.ensure_one()
        date = super()._get_currency_convert_date()
        
        # Only apply for incoming shipments
        if self.purchase_line_id and self.picking_id.picking_type_id.code == 'incoming':
            packing_list = self.picking_id.packing_lists_id
            if packing_list and packing_list.type == 'receipt' and packing_list.schedule_date:
                return packing_list.schedule_date.date()
                
        return date

