import re

from odoo import models, fields, api, _
from odoo.exceptions import ValidationError, UserError

ACCOUNT_DOMAIN = "['&', ('deprecated', '=', False), ('account_type', 'not in', ('asset_receivable','liability_payable','asset_cash','liability_credit_card','off_balance'))]"


class ProductTemplate(models.Model):
    _inherit = "product.template"

    _sql_constraints = [
        ('unique_default_code', 'UNIQUE(default_code)', 'The combination of Stock Code must be unique.')
    ]

    @api.model
    def _default_categ_id(self):
        return False

    categ_id = fields.Many2one(
        'product.category', 'Product Category',
        change_default=True, default=_default_categ_id, group_expand='_read_group_categ_id',
        required=True)
    main_product_category = fields.Char(string='Main', compute='_compute_category_names', store=True)
    group_product_category = fields.Char(string='Group', compute='_compute_category_names', store=True)
    sub_product_category = fields.Char(string='Sub', compute='_compute_category_names', store=True)

    show_property_product_valuation_account_id = fields.Many2one(
        related="categ_id.property_stock_valuation_account_id",
        string="Valuation Account",
        readonly=False,
    )

    show_property_product_account_production_cost_id = fields.Many2one(
        related="categ_id.property_stock_account_production_cost_id",
        string="Production Cost Account",
        readonly=False,
    )

    show_property_product_account_current_asset_categ_id = fields.Many2one(
        related="categ_id.property_stock_account_current_asset_categ_id",
        string="Current Asset Account",
        readonly=False,
    )

    show_property_product_account_current_liability_categ_id = fields.Many2one(
        related="categ_id.property_stock_account_current_liability_categ_id",
        string="Current Liability Account",
        readonly=False,
    )

    show_property_product_account_output_categ_id = fields.Many2one(
        related="categ_id.property_stock_account_output_categ_id",
        string="Output Account",
        readonly=False,
    )

    show_property_product_account_input_categ_id = fields.Many2one(
        related="categ_id.property_stock_account_input_categ_id",
        string="Input Account",
        readonly=False,
    )

    show_property_product_journal = fields.Many2one(
        related="categ_id.property_stock_journal",
        string="Stock Journal",
        readonly=False,
    )

    show_property_product_downpayment_categ_id = fields.Many2one(
        related="categ_id.property_account_downpayment_categ_id",
        string="Downpayment Account",
        readonly=False,
    )

    show_property_product_expense_categ_id = fields.Many2one(
        related="categ_id.property_account_expense_categ_id",
        string="Expense Account",
        readonly=False,
    )

    show_property_product_income_categ_id = fields.Many2one(
        related="categ_id.property_account_income_categ_id",
        string="Income Account",
        readonly=False,
    )

    show_property_product_creditor_price_difference_categ = fields.Many2one(
        related="categ_id.property_account_creditor_price_difference_categ",
        string="Creditor Price Difference Account",
        readonly=False,
    )
    service_product_type = fields.Selection([
        ('is_tc_product', 'TC Product'), ('is_labour', 'Labour'), ('is_discount', 'Discount')],
        string="Service Type",
    )

    def _set_category_accounts(self):
        for rec in self:
            if rec.categ_id:
                rec.property_account_income_id = (
                    rec.categ_id.property_account_income_categ_id
                )
                rec.property_account_expense_id = (
                    rec.categ_id.property_account_expense_categ_id
                )

    @api.onchange('categ_id')
    def _onchange_categ_id(self):
        self._set_category_accounts()

    @api.depends('categ_id', 'categ_id.parent_id', 'categ_id.parent_id.parent_id')
    def _compute_category_names(self):
        for product in self:
            cat = product.categ_id
            product.main_product_category = cat.parent_id.parent_id.name if cat and cat.parent_id and cat.parent_id.parent_id else (
                cat.parent_id.name if cat and cat.parent_id else cat.name if cat else False)
            product.group_product_category = cat.parent_id.name if cat and cat.parent_id else False
            product.sub_product_category = cat.name if cat else False

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('name'):
                vals['name'] = self.format_name(vals['name'])
        records = super().create(vals_list)
        records._set_category_accounts()

        return records

    def write(self, vals):
        result = super().write(vals)
        if 'categ_id' in vals:
            self._set_category_accounts()
        return result



    product_group = fields.Many2one('product.group', string='Product Group')
    group = fields.Char(
        string="Product Group", readonly=True, store=True)
    group_code = fields.Char(
        string="Group Code", readonly=True, store=True)
    stock_category = fields.Char(
        string="Stock Category", readonly=True, store=True)
    stock_category_code = fields.Char(
        string="Stock Category Code", readonly=True, store=True)
    stock_code = fields.Char(string="Stock Code")
    product_color = fields.Many2one('product.color', string='Color')
    product_grade = fields.Many2one('product.grade', string='Grade')
    # product_size = fields.Many2one('product.size', string='Size')
    # product_thick = fields.Many2one('product.thick', string='Thick')
    # product_width = fields.Many2one('product.width', string='Width')
    # product_density = fields.Many2one('product.density', string='Density')
    size = fields.Char(string='Size')
    thick = fields.Float(string='Thick', digits=(16, 4))
    width = fields.Float(string='Width', digits=(16, 4))
    length = fields.Float(string='Length', digits=(16, 4))
    density = fields.Float(string='Density', digits=(16, 4))
    u_thick = fields.Float(string='U.Thick', digits=(16, 4))
    u_width = fields.Float(string='U.Width', digits=(16, 4))
    l_density = fields.Float(string='L.Density', digits=(16, 4))
    l_thickness = fields.Float(string='L.Thickness', digits=(16, 4))
    l_width = fields.Float(string='L.Width', digits=(16, 4))
    class_id = fields.Many2one('product.class', string='Product Class')
    product_class = fields.Char(
        string="Product Class", readonly=True, store=True)
    class_code = fields.Char(
        string="Class Code", readonly=True, store=True)
    brand_id = fields.Many2one('product.brand', string="Brand")
    specification = fields.Char(string='Specification')
    coating = fields.Char(string='Coating')
    coating_id = fields.Many2one('product.coating', string='Coating')
    model_id = fields.Many2one('product.model', string='Model')
    supplier_part_no = fields.Char(string='Supplier Part Number')
    old_code = fields.Char(string='Old Code')

    # def write(self, vals):
    #     """inherited method to format the name"""
    #     if 'name' in vals:
    #         vals['name'] = self.format_name(vals['name'])
    #     # To Detect Edit By User
    #     if 'validate_analytic' in self.env.context:
    #         """ Prevent editing if transactions exist """
    #         for product in self:
    #             # Check related transactions
    #             has_stock_moves = self.env['stock.move'].search_count([
    #                 ('product_id.product_tmpl_id', '=', product.id),
    #                 ('state', '!=', 'cancel')
    #             ]) > 0
    #
    #             has_quant = self.env['stock.quant'].search_count([
    #                 ('product_tmpl_id', '=', product.id),
    #                 ('quantity', '>', 0)
    #             ]) > 0
    #
    #             has_sales = self.env['sale.order.line'].search_count([
    #                 ('product_id.product_tmpl_id', '=', product.id)
    #             ]) > 0
    #
    #             has_purchase = self.env['purchase.order.line'].search_count([
    #                 ('product_id.product_tmpl_id', '=', product.id)
    #             ]) > 0
    #
    #             # Invoice (Posted)
    #             has_invoice = self.env['account.move.line'].search_count([
    #                 ('product_id.product_tmpl_id', '=', product.id),
    #                 ('move_id.state', '=', 'posted'),
    #                 ('move_id.move_type', 'in', ['out_invoice', 'in_invoice']),
    #             ]) > 0
    #
    #             has_inquiry = self.env['material.inquiry.line'].search_count([
    #                 ('product_id.product_tmpl_id', '=', product.id)
    #             ]) > 0
    #
    #             has_requisition = self.env['material.requisition.items'].search_count([
    #                 ('product_id.product_tmpl_id', '=', product.id)
    #             ]) > 0
    #
    #             # Delivery (Outgoing)
    #             has_delivery = self.env['stock.move'].search_count([
    #                 ('product_id.product_tmpl_id', '=', product.id),
    #                 ('picking_id.picking_type_code', '=', 'outgoing'),
    #                 ('state', '=', 'done')
    #             ]) > 0
    #
    #             # Receipt (Incoming Picking)
    #             has_receipt = self.env['stock.move'].search_count([
    #                 ('product_id.product_tmpl_id', '=', product.id),
    #                 ('picking_id.picking_type_code', '=', 'incoming'),
    #                 ('state', '=', 'done')
    #             ]) > 0
    #             # If any transaction exists → block editing
    #             if (
    #                     has_stock_moves or has_quant or has_sales or has_purchase or has_invoice or has_inquiry or has_requisition or has_delivery or has_receipt):
    #                 raise UserError(_("You cannot modify this product because it already has transactions."))
    #
    #     return super(ProductTemplate, self).write(vals)

    def format_name(self, name):
        """format the name of the product"""
        if not name:
            return name
        words = name.split()
        formatted_words = []

        for word in words:
            if word.isupper() or re.search(r'\d', word):
                formatted_words.append(word)
            else:
                formatted_words.append(word.capitalize())

        return ' '.join(formatted_words)

    @api.constrains('thick', 'width', 'length', 'density', 'categ_id', 'formula_type')
    def _check_calculation_required_fields(self):
        for product in self:
            category = product.categ_id
            formula_type = product.formula_type
            if category and category.calculation_required:
                missing_fields = []

                if formula_type == 'type_1':
                    if not product.thick:
                        missing_fields.append('Thick')
                    if not product.width:
                        missing_fields.append('Width')
                    if not product.length:
                        missing_fields.append('Length')
                    if not product.density:
                        missing_fields.append('Density')

                elif formula_type == 'type_2':
                    if not product.length:
                        missing_fields.append('Length')
                    if not product.density:
                        missing_fields.append('Density')

                if missing_fields:
                    raise ValidationError(
                        _("The following fields are required for formula '%s': %s") % (
                            formula_type, ", ".join(missing_fields))
                    )


class ProductCategory(models.Model):
    _inherit = 'product.category'

    code = fields.Char(string='Code', size=10)
    short_name = fields.Char(string='Short Name')
    calculation_required = fields.Boolean(string='Calculation Required')
    category_level = fields.Selection([('level_1', 'Level1'), ('level_2', 'Level2'), ('level_3', 'Level3')],
                                      string='Category Level')
    main_name = fields.Char(string='Main', compute='_compute_names', store=True)
    group_name = fields.Char(string='Group', compute='_compute_names', store=True)
    sub_name = fields.Char(string='Sub', compute='_compute_names', store=True)
    category_code = fields.Char('Category Code')

    # print_categ_id = fields.Many2one('print.product.category', string="Printed Category")

    @api.depends('name', 'parent_id')
    def _compute_names(self):
        for cat in self:
            # Reset all
            cat.main_name = False
            cat.group_name = False
            cat.sub_name = False

            # LEVEL 1 — MAIN
            if not cat.parent_id:
                cat.category_level = 'level_1'
                cat.main_name = cat.name

            # LEVEL 2 — GROUP
            elif cat.parent_id and not cat.parent_id.parent_id:
                cat.category_level = 'level_2'
                cat.main_name = cat.parent_id.name
                cat.group_name = cat.name

            # LEVEL 3 — SUB
            else:
                cat.category_level = 'level_3'
                cat.main_name = cat.parent_id.parent_id.name
                cat.group_name = cat.parent_id.name
                cat.sub_name = cat.name

    @api.constrains('short_name', 'code', 'parent_id')
    def _check_required_if_has_parent(self):
        for record in self:
            if not record.parent_id:
                if not record.short_name or not record.code:
                    raise UserError("this is parent category,please fill short name and code.")

    # _sql_constraints = [
    #     ('unique_code_short_name', 'UNIQUE(code, short_name)', 'The combination of Code and Short Name must be unique.')
    # ]
    _sql_constraints = [
        ('unique_code', 'UNIQUE(code)', 'Code must be unique.'),
        # ('unique_short_name', 'UNIQUE(short_name)', 'Short Name must be unique.'),
        ('unique_category_code', 'UNIQUE(category_code)', 'Category Code must be unique.')
    ]

    @api.model_create_multi
    def create(self, vals_list):
        """
        Format 'name' and generate 'category_code' if missing before creation.
        Supports creating multiple records at once.
        """
        for vals in vals_list:
            # Format the name
            if 'name' in vals and vals['name']:
                vals['name'] = self.format_name(vals['name'])

            # Generate category_code if category_level is provided and code missing
            if vals.get('category_level') and not vals.get('category_code'):
                vals['category_code'] = self._generate_category_code(vals['category_level'])

        return super(ProductCategory, self).create(vals_list)

    # def write(self, vals):
    #     """inherited method to format the name"""
    #     if 'name' in vals:
    #         vals['name'] = self.format_name(vals['name'])
    #     # To Detect Edit By User
    #     if 'params' in self.env.context:
    #         """ Prevent editing if transactions exist """
    #         for product in self:
    #             # Check related transactions
    #             has_stock_moves = self.env['stock.move'].search_count([
    #                 ('product_id.product_tmpl_id', '=', product.id),
    #                 ('state', '!=', 'cancel')
    #             ]) > 0
    #
    #             has_quant = self.env['stock.quant'].search_count([
    #                 ('product_tmpl_id', '=', product.id),
    #                 ('quantity', '>', 0)
    #             ]) > 0
    #
    #             has_sales = self.env['sale.order.line'].search_count([
    #                 ('product_id.product_tmpl_id', '=', product.id)
    #             ]) > 0
    #
    #             has_purchase = self.env['purchase.order.line'].search_count([
    #                 ('product_id.product_tmpl_id', '=', product.id)
    #             ]) > 0
    #
    #             # Invoice (Posted)
    #             has_invoice = self.env['account.move.line'].search_count([
    #                 ('product_id.product_tmpl_id', '=', product.id),
    #                 ('move_id.state', '=', 'posted'),
    #                 ('move_id.move_type', 'in', ['out_invoice', 'in_invoice']),
    #             ]) > 0
    #
    #             has_inquiry = self.env['material.inquiry.line'].search_count([
    #                 ('product_id.product_tmpl_id', '=', product.id)
    #             ]) > 0
    #
    #             has_requisition = self.env['material.requisition.items'].search_count([
    #                 ('product_id.product_tmpl_id', '=', product.id)
    #             ]) > 0
    #
    #             # Delivery (Outgoing)
    #             has_delivery = self.env['stock.move'].search_count([
    #                 ('product_id.product_tmpl_id', '=', product.id),
    #                 ('picking_id.picking_type_code', '=', 'outgoing'),
    #                 ('state', '=', 'done')
    #             ]) > 0
    #
    #             # Receipt (Incoming Picking)
    #             has_receipt = self.env['stock.move'].search_count([
    #                 ('product_id.product_tmpl_id', '=', product.id),
    #                 ('picking_id.picking_type_code', '=', 'incoming'),
    #                 ('state', '=', 'done')
    #             ]) > 0
    #
    #             # If any transaction exists → block editing
    #             if (
    #                     has_stock_moves or has_quant or has_sales or has_purchase or has_invoice or has_inquiry or has_requisition or has_delivery or has_receipt):
    #                 raise UserError(_("You cannot modify this product because it already has transactions."))
    #
    #     return super(ProductCategory, self).write(vals)

    def format_name(self, name):
        """format the name of the product"""
        if not name:
            return name
        words = name.split()
        formatted_words = []

        for word in words:
            if word.isupper() or re.search(r'\d', word):
                formatted_words.append(word)
            else:
                formatted_words.append(word.capitalize())

        return ' '.join(formatted_words)

    @api.onchange('parent_id')
    def onchange_parent_id(self):
        for rec in self:
            if rec.parent_id:
                rec.order_type = rec.parent_id.order_type
                rec.property_cost_method = rec.parent_id.property_cost_method
                rec.property_valuation = rec.parent_id.property_valuation
                rec.property_account_creditor_price_difference_categ = rec.parent_id.property_account_creditor_price_difference_categ
                rec.property_account_income_categ_id = rec.parent_id.property_account_income_categ_id
                rec.property_account_expense_categ_id = rec.parent_id.property_account_expense_categ_id
                rec.property_account_downpayment_categ_id = rec.parent_id.property_account_downpayment_categ_id
                rec.property_stock_valuation_account_id = rec.parent_id.property_stock_valuation_account_id
                rec.property_stock_account_input_categ_id = rec.parent_id.property_stock_account_input_categ_id
                rec.property_stock_account_output_categ_id = rec.parent_id.property_stock_account_output_categ_id
                rec.property_stock_journal = rec.parent_id.property_stock_journal
                rec.property_stock_account_current_liability_categ_id = rec.parent_id.property_stock_account_current_liability_categ_id
                rec.property_stock_account_current_asset_categ_id = rec.parent_id.property_stock_account_current_asset_categ_id
                rec.property_stock_account_production_cost_id = rec.parent_id.property_stock_account_production_cost_id

    @api.onchange('category_level')
    def _onchange_category_level_generate_code(self):
        for rec in self:
            if rec.category_level:
                rec.category_code = self._generate_category_code(rec.category_level)

    def _generate_category_code(self, level):
        if level == 'level_2':
            last = self.search([('category_level', '=', 'level_2'),
                                ('category_code', '!=', False)],
                               order='category_code desc', limit=1)
            return str(int(last.category_code) + 1) if last else '10'
        elif level == 'level_3':
            last = self.search([('category_level', '=', 'level_3'),
                                ('category_code', '!=', False)],
                               order='category_code desc', limit=1)
            return str(int(last.category_code) + 1) if last else '100'
        return False
