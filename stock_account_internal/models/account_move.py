from odoo import api, fields, models


class AccountMoveLine(models.Model):
    _inherit = 'account.move.line'

    def _compute_account_id(self):
        res = super()._compute_account_id()
        for line in self:
            if line.move_id.move_type == 'out_invoice' and line.display_type == 'product' and line.product_id:
                if line.move_id.partner_id and line.move_id.partner_id.partner_type_id:
                    # if line.move_id.partner_id.partner_type_id.type.lower() == 'local' and line.product_id.categ_id.property_internal_stock_account_income_categ_id:
                    #     line.account_id = line.product_id.categ_id.property_internal_stock_account_income_categ_id.id
                    # if line.move_id.partner_id.partner_type_id.type.lower() == 'oversea' and line.product_id.categ_id.property_external_stock_account_income_categ_id:
                    #     line.account_id = line.product_id.categ_id.property_external_stock_account_income_categ_id.id
                    config_ids = line.product_id.categ_id.account_config_line.filtered(lambda x: x.partner_type_id == line.move_id.partner_id.partner_type_id)
                    if config_ids:
                        config_id = config_ids[0]
                        line.account_id = config_id.account_id.id
        return res
