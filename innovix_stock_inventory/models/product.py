from odoo import models, fields, api, _


class Product(models.Model):
    _inherit = "product.product"

    def has_stock_movement(self, product_id, location_id):
        product_id = self.env['product.product'].browse(product_id)
        product_id.check_access_rights('read')
        product_id.check_access_rule('read')
        result = False
        location_id = self.env['stock.location'].browse(location_id)
        if product_id and location_id:
            result = bool(self.env['stock.move'].search([
                ('product_id', '=', product_id.id),
                '|',
                ('location_id', '=', location_id.id),
                ('location_dest_id', '=', location_id.id),
            ], limit=1))
        return result

    @api.model
    def get_theoretical_quantity(self, product_id, location_id, lot_id=None, package_id=None, owner_id=None, to_uom=None):
        product_id = self.env['product.product'].browse(product_id)
        product_id.check_access_rights('read')
        product_id.check_access_rule('read')

        location_id = self.env['stock.location'].browse(location_id)
        lot_id = self.env['stock.lot'].browse(lot_id)
        package_id = self.env['stock.quant.package'].browse(package_id)
        owner_id = self.env['res.partner'].browse(owner_id)
        to_uom = self.env['uom.uom'].browse(to_uom)
        quants = self.env['stock.quant']._gather(
            product_id,
            location_id,
            lot_id=lot_id,
            package_id=package_id,
            owner_id=owner_id,
            strict=True,
        )
        theoretical_quantity = sum(quant.quantity for quant in quants)
        if to_uom and product_id.uom_id != to_uom:
            theoretical_quantity = product_id.uom_id._compute_quantity(theoretical_quantity, to_uom, rounding_method='HALF-UP')
        return theoretical_quantity


# close code, fixed code updates is in stock_move.py
# class ProductTemplate(models.Model):
#     _inherit = "product.template"
#
#     def _get_product_accounts(self):
#         """ Add the stock accounts related to product to the result of super()
#         @return: dictionary which contains information regarding stock accounts and super (income+expense accounts)
#         """
#         accounts = super(ProductTemplate, self)._get_product_accounts()
#         print ('_get_product_accounts.....', self._context)
#         if self.categ_id.property_stock_account_current_liability_categ_id:
#             accounts.update({
#                 'stock_input': self.categ_id.property_stock_account_current_liability_categ_id,
#             })
#         if self.categ_id.property_stock_account_current_asset_categ_id:
#             accounts.update({
#                 'stock_output': self.categ_id.property_stock_account_current_asset_categ_id,
#             })
#         return accounts


class ProductCategory(models.Model):
    _inherit = 'product.category'

    # domain="[('deprecated', '=', False), ('account_type', 'in', ['income', 'income_other'])]",
    property_stock_account_current_liability_categ_id = fields.Many2one(
        'account.account', 'Stock Income', company_dependent=True, ondelete='restrict', check_company=True)
    # domain="[('deprecated', '=', False), ('account_type', 'in', ['expense', 'expense_direct_cost'])]",
    property_stock_account_current_asset_categ_id = fields.Many2one(
        'account.account', 'Stock Expense', company_dependent=True, ondelete='restrict', check_company=True)
