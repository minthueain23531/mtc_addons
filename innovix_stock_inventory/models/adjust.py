from odoo import _, api, fields, models
from odoo.exceptions import UserError, ValidationError
from odoo.tools import float_compare, float_is_zero
from odoo.addons.dynamic_sequence_by_model.dynamic_sequence_by_model import (
    get_dynamic_sequence,
)


class StockInventory(models.Model):
    _name = 'stock.inventory'
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _rec_name = 'sequence'
    _description = "Stock Inventory"

    name = fields.Char(
        string='Inventory Reference',
        default="Inventory",
        required=True,
    )
    date = fields.Datetime(
        'Inventory Date',
        required=True,
        default=fields.Datetime.now,
        help="If the inventory adjustment is not validated, date at which the theoritical quantities have been checked.\n"
             "If the inventory adjustment is validated, date at which the inventory adjustment has been validated.")
    line_ids = fields.One2many(
        'stock.inventory.line',
        'inventory_id',
        string='Inventories',
        copy=False,
    )

    move_ids = fields.One2many(
        'stock.move',
        'inventory_id',
        string='Created Moves',
    )
    state = fields.Selection(string='Status', selection=[
        ('draft', 'Draft'),
        ('cancel', 'Cancelled'),
        ('confirm', 'In Progress'),
        ('done', 'Validated')],
                             copy=False, index=True, readonly=True, tracking=True,
                             default='draft')
    company_id = fields.Many2one(
        'res.company',
        string='Company',
        index=True,
        required=True,
        default=lambda self: self.env.company,
    )

    location_ids = fields.Many2many(
        'stock.location',
        string='Locations',
        domain="[('company_id', '=', company_id), ('usage', 'in', ['internal', 'transit'])]",
    )

    product_ids = fields.Many2many(
        'product.product',
        string='Products',
        check_company=True,
        domain="[('type', '=', 'consu'), '|', ('company_id', '=', False), ('company_id', '=', company_id)]",
    )
    start_empty = fields.Boolean('Empty Inventory',
                                 help="Allows to start with an empty inventory.")
    prefill_counted_quantity = fields.Selection(string='Counted Quantities',
                                                help="Allows to start with a pre-filled counted quantity for each lines or "
                                                     "with all counted quantities set to zero.", default='counted',
                                                selection=[('counted', 'Default to stock on hand'),
                                                           ('zero', 'Default to zero')])
    exhausted = fields.Boolean(
        string='Include Exhausted Products',
        help="Include also products with quantity of 0")
    categ_ids = fields.Many2many('product.category', string="Category")
    location_id = fields.Many2one('stock.location', string="Location", tracking=True,
                                  domain="[('usage', '=', 'internal')]")
    type = fields.Selection([('category', 'Category'), ('product', 'Product')], string="Type", required=True,
                            default='product')
    adjust_type = fields.Selection(string='Adjustment Type', selection=[
        ('type_1', 'Ground Stock Adjustment'),
        ('type_2', 'Physical Adjustment')], default='type_1')
    sequence = fields.Char(string='Sequence', readonly=True)

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            prefix = 'RSADJ' if vals.get('adjust_type') == 'type_1' else 'PADJ'
            vals["sequence"] = get_dynamic_sequence(self, prefix, '') or _("New")
        return super().create(vals_list)

    def action_view_stock_valuation(self):
        self.ensure_one()
        domain = [('stock_move_id.inventory_id', '=', self.id)]
        action = {
            'name': _('Valuation'),
            'type': 'ir.actions.act_window',
            'res_model': 'stock.valuation.layer',
            'view_type': 'list',
            'view_mode': 'list,form',
            'domain': domain,
        }
        return action

    def post_inventory(self):
        # The inventory is posted as a single step which means quants cannot be moved from an internal location to another using an inventory
        # as they will be moved to inventory loss, and other quants will be created to the encoded quant location. This is a normal behavior
        # as quants cannot be reuse from inventory location (users can still manually move the products before/after the inventory if they want).
        self.mapped('move_ids').filtered(lambda move: move.state != 'done')._action_done()
        return True

    def action_validate(self):
        if not self.exists():
            return
        self.ensure_one()
        # Check missing UOM before validation
        missing_uom_lines = self.line_ids.filtered(
            lambda line: not line.product_uom_id
        )
        if missing_uom_lines:
            raise UserError(_(
                "Please select Product Unit of Measure "
                "for all inventory lines before validating."
            ))

        if not self.env.user.has_group('stock.group_stock_manager'):
            raise UserError(_("Only a stock manager can validate an inventory adjustment."))
        if self.state != 'confirm':
            raise UserError(_(
                "You can't validate the inventory '%s', maybe this inventory "
                "has been already validated or isn't ready.", self.name))
        inventory_lines = self.line_ids.filtered(
            lambda line: line.product_id.tracking in ('lot', 'serial')
            and not line.prod_lot_id
            and not float_is_zero(
                line.difference_qty,
                precision_rounding=line.product_id.uom_id.rounding,
            )
        )
        if inventory_lines:
            wiz_lines = [(0, 0, {'product_id': product.id, 'tracking': product.tracking}) for product in
                         inventory_lines.mapped('product_id')]
            wiz = self.env['stock.track.confirmation'].create({'inventory_id': self.id, 'tracking_line_ids': wiz_lines})
            return {
                'name': _('Tracked Products in Inventory Adjustment'),
                'type': 'ir.actions.act_window',
                'view_mode': 'form',
                'views': [(False, 'form')],
                'res_model': 'stock.track.confirmation',
                'target': 'new',
                'res_id': wiz.id,
            }
        self._action_done()
        self.line_ids._check_company()
        self._check_company()
        return True

    def _action_done(self):
        negative = next((line for line in self.mapped('line_ids') if
                         line.product_qty < 0 and line.product_qty != line.theoretical_qty), False)
        if negative:
            raise UserError(_(
                'You cannot set a negative product quantity in an inventory line:\n\t%s - qty: %s',
                negative.product_id.display_name,
                negative.product_qty
            ))
        self.action_check()
        self.post_inventory()
        self.write({'state': 'done', 'date': fields.Datetime.now()})
        return True

    def action_check(self):
        """ Checks the inventory and computes the stock move to do """
        # tde todo: clean after _generate_moves
        for inventory in self.filtered(lambda x: x.state not in ('done', 'cancel')):
            # first remove the existing stock moves linked to this inventory
            inventory.with_context(prefetch_fields=False).mapped('move_ids').unlink()
            inventory.line_ids._generate_moves()

    def action_start(self):
        self.ensure_one()
        self._action_start()
        self._check_company()
        self.set_lines()
        return self.action_open_inventory_lines()

    def set_lines(self):
        product_ids = self.product_ids
        if self.type == 'category':
            if self.categ_ids:
                product_ids = self.env['product.product'].search([('categ_id', 'in', self.categ_ids.ids)])
        if product_ids:
            self.set_lines_by_product(product_ids)

    def set_lines_by_product(self, item_ids):
        self.line_ids = [(5, 0, 0)]
        lines = []
        for item in item_ids:
            # if item.has_stock_movement(item.id, self.location_id.id):
            lines.append((0, 0, {
                'product_id': item.id,
                'location_id': self.location_id.id,
                'product_uom_id': item.uom_id.id,
                # 'theoretical_qty': item.get_theoretical_quantity(item.id, self.location_id.id),
            }))
        self.line_ids = lines

    def action_open_inventory_lines(self):
        self.ensure_one()
        action = {
            'type': 'ir.actions.act_window',
            'view_mode': 'list',
            'name': _('Inventory Lines'),
            'res_model': 'stock.inventory.line',
        }
        context = {
            'default_is_editable': True,
            'default_inventory_id': self.id,
            'default_company_id': self.company_id.id,
            'default_location_id': self.location_id.id,
            'active_model': 'stock.inventory',
            'active_ids': self.ids,
            'hide_approve_cost': True if self.adjust_type == 'type_2' else False,
            'hide_counted': True if self.adjust_type == 'type_2' else False,
        }
        # Define domains and context
        # ('product_id', 'in', self.product_ids.ids),
        domain = [
            ('inventory_id', '=', self.id),
            ('location_id.usage', 'in', ['internal', 'transit'])
        ]
        if self.location_ids:
            context['default_location_id'] = self.location_ids[0].id
            if len(self.location_ids) == 1:
                if not self.location_ids[0].child_ids:
                    context['readonly_location_id'] = True
        action['view_id'] = self.env.ref('innovix_stock_inventory.stock_inventory_line_tree').id

        action['context'] = context
        action['domain'] = domain
        return action

    # def _get_quantities(self):
    #     """Return quantities group by product_id, location_id, lot_id, package_id and owner_id
    #
    #     :return: a dict with keys as tuple of group by and quantity as value
    #     :rtype: dict
    #     """
    #     self.ensure_one()
    #     if self.location_ids:
    #         domain_loc = [('id', 'child_of', self.location_ids.ids)]
    #     else:
    #         domain_loc = [('company_id', '=', self.company_id.id), ('usage', 'in', ['internal', 'transit'])]
    #     locations_ids = [l['id'] for l in self.env['stock.location'].search_read(domain_loc, ['id'])]
    #
    #     domain = [('company_id', '=', self.company_id.id),
    #               ('quantity', '!=', '0'),
    #               ('location_id', 'in', locations_ids)]
    #     if self.prefill_counted_quantity == 'zero':
    #         domain.append(('product_id.active', '=', True))
    #
    #     if self.product_ids:
    #         domain = expression.AND([domain, [('product_id', 'in', self.product_ids.ids)]])
    #
    #     fields = ['product_id', 'location_id', 'lot_id', 'package_id', 'owner_id', 'quantity:sum']
    #     group_by = ['product_id', 'location_id', 'lot_id', 'package_id', 'owner_id']
    #
    #     quants = self.env['stock.quant'].read_group(domain, fields, group_by, lazy=False)
    #     return {(
    #         quant['product_id'] and quant['product_id'][0] or False,
    #         quant['location_id'] and quant['location_id'][0] or False,
    #         quant['lot_id'] and quant['lot_id'][0] or False,
    #         quant['package_id'] and quant['package_id'][0] or False,
    #         quant['owner_id'] and quant['owner_id'][0] or False):
    #         quant['quantity'] for quant in quants
    #     }

    def _action_start(self):
        """ Confirms the Inventory Adjustment and generates its inventory lines
        if its state is draft and don't have already inventory lines (can happen
        with demo data or tests).
        """
        for inventory in self:
            if inventory.state != 'draft':
                continue
            if inventory.type == 'product' and not inventory.product_ids:
                raise UserError(_('Please add product in the inventory.'))
            elif inventory.type == 'category' and not inventory.categ_ids:
                raise UserError(_('Please add category in the inventory.'))
            vals = {
                'state': 'confirm',
                'date': fields.Datetime.now()
            }
            inventory.write(vals)


class InventoryLine(models.Model):
    _name = "stock.inventory.line"
    _description = "Inventory Line"
    _order = "product_id, inventory_id, location_id, prod_lot_id"

    def _domain_location_id(self):
        return "[('company_id', '=', company_id), ('usage', 'in', ['internal', 'transit'])]"

    def _domain_product_id(self):
        return "[('type', '=', 'consu'), '|', ('company_id', '=', False), ('company_id', '=', company_id)]"

    is_editable = fields.Boolean(help="Technical field to restrict editing.")
    inventory_id = fields.Many2one(
        'stock.inventory', 'Inventory', check_company=True,
        index=True, ondelete='cascade')
    partner_id = fields.Many2one('res.partner', 'Owner', check_company=True)
    product_id = fields.Many2one(
        'product.product', 'Product', check_company=True, index=True, required=True,
        domain="[('id', 'in', filter_product_ids)]")
    product_code = fields.Char(string="Product Code", related="product_id.code")
    filter_product_ids = fields.Many2many('product.product', string='Filter Product',
                                          compute='compute_filter_product_ids')
    product_uom_id = fields.Many2one(
        'uom.uom', 'Product Unit of Measure',
        domain="[('category_id', '=', product_uom_category_id)]",
        )
    product_uom_category_id = fields.Many2one(related="product_id.uom_id.category_id")
    product_qty = fields.Float(
        'Counted Quantity',
        digits='Product Unit of Measure', default=0)
    categ_id = fields.Many2one(related='product_id.categ_id', store=True)
    location_id = fields.Many2one(
        'stock.location', 'Location', check_company=True,
        domain=lambda self: self._domain_location_id(),
        index=True, required=True)
    package_id = fields.Many2one(
        'stock.quant.package', 'Pack', index=True, check_company=True,
        domain="[('location_id', '=', location_id)]",
    )
    company_id = fields.Many2one(
        'res.company', 'Company', related='inventory_id.company_id',
        index=True, readonly=True, store=True)
    prod_lot_id = fields.Many2one(
        'stock.lot',
        string='Lot/Serial Number', check_company=True,
        domain="[('product_id', '=', product_id)]",
    )
    quant_lot_ids = fields.Many2many(
        'stock.lot', string='Available Lots', compute='_compute_quant_lot_ids')

    state = fields.Selection(string='Status', related='inventory_id.state')
    theoretical_qty = fields.Float(
        'Theoretical Quantity',
        digits='Product Unit of Measure', compute='compute_theoretical_qty', store=True)
    difference_qty = fields.Float('Difference (Base)', compute='_compute_difference',
                                  help="Indicates the gap between the product's theoretical quantity and its newest quantity.",
                                  readonly=True, digits='Product Unit of Measure', search="_search_difference_qty")
    inventory_date = fields.Datetime('Inventory Date', readonly=False,
                                     default=fields.Datetime.now,
                                     help="Last date at which the On Hand Quantity has been computed.")
    # outdated = fields.Boolean(string='Quantity outdated',
    #     compute='_compute_outdated', search='_search_outdated')
    product_tracking = fields.Selection(string='Tracking', related='product_id.tracking', readonly=True)
    current_cost = fields.Float('Current Cost', related='product_id.standard_price')
    submit_cost = fields.Float('Submit Cost')
    approve_cost = fields.Float('Approve Cost', compute='compute_approve_cost', store=True, readonly=False)
    able_to_edit = fields.Boolean(compute='compute_able_to_edit')
    is_inventory_uom = fields.Boolean('Is Inventory Uom', compute='_compute_is_inventory_uom')
    surplus = fields.Float(string="Surplus", copy=False, digits='Product Unit of Measure')
    deficit = fields.Float(string="Deficit", copy=False, digits='Product Unit of Measure')
    is_lot = fields.Boolean('Lot Product',compute='compute_lot_product', store=True, readonly=False)

    @api.depends('product_id', 'location_id')
    def _compute_quant_lot_ids(self):
        for line in self:
            if line.product_id and line.location_id:
                line.quant_lot_ids = self.env['stock.quant'].search([
                    ('product_id', '=', line.product_id.id),
                    ('location_id', '=', line.location_id.id),
                    ('lot_id', '!=', False),
                ]).mapped('lot_id')
            else:
                line.quant_lot_ids = False

    @api.depends('product_id')
    def compute_lot_product(self):
        for line in self:
            line.is_lot = line.product_id.tracking == 'lot'



    @api.onchange('surplus')
    def _onchange_surplus(self):
        if self.surplus:
            self.deficit = 0.0

    @api.onchange('deficit')
    def _onchange_deficit(self):
        if self.deficit:
            self.surplus = 0.0

    @api.constrains('surplus', 'deficit')
    def _check_physical_quantities(self):
        for line in self:
            if line.surplus < 0.0 or line.deficit < 0.0:
                raise ValidationError(_("Surplus and deficit quantities cannot be negative."))
            if line.surplus and line.deficit:
                raise ValidationError(_("Enter either a surplus or a deficit, not both."))

    @api.depends('product_id')
    def _compute_is_inventory_uom(self):
        for rec in self:
            rec.is_inventory_uom = True if rec.product_id.inventory_uom_id else False

    @api.depends_context('uid')
    def compute_able_to_edit(self):
        for rec in self:
            rec.able_to_edit = self.env.user.has_group('account.group_account_invoice')

    @api.depends(
        'inventory_id',
        'inventory_id.type',
        'inventory_id.product_ids',
        'inventory_id.categ_ids',
    )
    def compute_filter_product_ids(self):
        for rec in self:
            if rec.inventory_id:
                product_ids = rec.inventory_id.product_ids
                if rec.inventory_id.type == 'category':
                    if rec.inventory_id.categ_ids:
                        product_ids = self.env['product.product'].search(
                            [('categ_id', 'in', rec.inventory_id.categ_ids.ids)])
                rec.filter_product_ids = [(6, 0, product_ids.ids)]

    @api.onchange('product_id')
    def set_filter_item_ids(self):
        self.compute_filter_product_ids()

    @api.depends('submit_cost', 'product_id')
    def compute_approve_cost(self):
        for rec in self:
            if rec.submit_cost > 0:
                rec.approve_cost = rec.submit_cost
            else:
                rec.approve_cost = rec.product_id.standard_price

    def _get_move_values(self, qty, location_id, location_dest_id, out):
        self.ensure_one()
        base_qty = self.product_uom_id._compute_quantity(qty, self.product_id.uom_id, rounding_method='HALF-UP')
        return {
            'name': _('INV:') + (self.inventory_id.name or ''),
            'product_id': self.product_id.id,
            'product_uom': self.product_uom_id.id,
            'product_uom_qty': qty,
            'date': self.inventory_date,
            'back_date': self.inventory_date,
            'company_id': self.inventory_id.company_id.id,
            'inventory_id': self.inventory_id.id,
            'state': 'confirmed',
            'restrict_partner_id': self.partner_id.id,
            'location_id': location_id,
            'is_inventory': True,
            'price_unit': self.approve_cost,
            'custom_unit_cost': self.approve_cost,
            'picked': True,
            'location_dest_id': location_dest_id,
            'move_line_ids': [(0, 0, {
                'product_id': self.product_id.id,
                'lot_id': self.prod_lot_id.id,
                'quantity': base_qty,
                'product_uom_id': self.product_id.uom_id.id,
                'package_id': out and self.package_id.id or False,
                'result_package_id': (not out) and self.package_id.id or False,
                'location_id': location_id,
                'location_dest_id': location_dest_id,
                'owner_id': self.partner_id.id,
            })]
        }

    def _get_virtual_location(self):
        return self.product_id.with_company(self.company_id).property_stock_inventory

    def _generate_moves(self):
        vals_list = []
        for line in self:
            virtual_location = line._get_virtual_location()
            rounding = line.product_id.uom_id.rounding
            if float_is_zero(line.difference_qty, precision_rounding=rounding):
                continue
            difference_qty = line.product_id.uom_id._compute_quantity(
                line.difference_qty, line.product_uom_id, rounding_method='HALF-UP'
            )
            if line.difference_qty > 0:  # found more than expected
                vals = line._get_move_values(difference_qty, virtual_location.id, line.location_id.id, False)
            else:
                vals = line._get_move_values(abs(difference_qty), line.location_id.id, virtual_location.id, True)

            vals_list.append(vals)
        return self.env['stock.move'].create(vals_list)

    @api.depends(
        'product_id',
        'product_uom_id',
        'location_id',
        'prod_lot_id',
        'package_id',
        'partner_id',
    )
    def compute_theoretical_qty(self):
        for rec in self:
            if rec.product_id and rec.product_uom_id and rec.location_id:
                rec.theoretical_qty = self.env['product.product'].get_theoretical_quantity(
                    rec.product_id.id,
                    rec.location_id.id,
                    lot_id=rec.prod_lot_id.id,
                    package_id=rec.package_id.id,
                    owner_id=rec.partner_id.id,
                    to_uom=rec.product_uom_id.id,
                )
            else:
                rec.theoretical_qty = 0.0

    # @api.model_create_multi
    # def create(self, vals_list):
    #     """ Override to handle the case we create inventory line without
    #     `theoretical_qty` because this field is usually computed, but in some
    #     case (typicaly in tests), we create inventory line without trigger the
    #     onchange, so in this case, we set `theoretical_qty` depending of the
    #     product's theoretical quantity.
    #     Handles the same problem with `product_uom_id` as this field is normally
    #     set in an onchange of `product_id`.
    #     Finally, this override checks we don't try to create a duplicated line.
    #     """
    #     for values in vals_list:
    #         # if 'theoretical_qty' not in values:
    #         theoretical_qty = self.env['product.product'].get_theoretical_quantity(
    #             values['product_id'],
    #             values['location_id'],
    #             lot_id=values.get('prod_lot_id'),
    #             package_id=values.get('package_id'),
    #             owner_id=values.get('partner_id'),
    #             to_uom=values.get('product_uom_id'),
    #         )
    #         values['theoretical_qty'] = theoretical_qty
    #         if 'product_id' in values and 'product_uom_id' not in values:
    #             values['product_uom_id'] = self.env['product.product'].browse(values['product_id']).uom_id.id
    #     res = super(InventoryLine, self).create(vals_list)
    #     res._check_no_duplicate_line()
    #     return res

    def _check_no_duplicate_line(self):
        for line in self:
            domain = [
                ('id', '!=', line.id),
                ('product_id', '=', line.product_id.id),
                ('location_id', '=', line.location_id.id),
                ('partner_id', '=', line.partner_id.id),
                ('prod_lot_id', '=', line.prod_lot_id.id),
                ('inventory_id', '=', line.inventory_id.id)]
            existings = self.search_count(domain)
            if existings:
                raise UserError(_("There is already one inventory adjustment line for this product,"
                                  " you should rather modify this one instead of creating a new one."))

    def action_refresh_quantity(self):
        return True

    @api.depends('product_qty', 'theoretical_qty', 'surplus', 'deficit', 'inventory_id.adjust_type')
    def _compute_difference(self):
        for line in self:
            product_qty = line.product_uom_id._compute_quantity(line.product_qty, line.product_id.uom_id,
                                                                rounding_method='HALF-UP')
            theoretical_qty = line.product_uom_id._compute_quantity(line.theoretical_qty, line.product_id.uom_id,
                                                                    rounding_method='HALF-UP')
            surplus = line.product_uom_id._compute_quantity(line.surplus, line.product_id.uom_id,
                                                            rounding_method='HALF-UP')
            deficit = line.product_uom_id._compute_quantity(line.deficit, line.product_id.uom_id,
                                                            rounding_method='HALF-UP')
            # line.difference_qty = product_qty - theoretical_qty
            if line.inventory_id.adjust_type == 'type_2':
                line.difference_qty = surplus - deficit
            else:
                line.difference_qty = product_qty - theoretical_qty

    @api.depends('inventory_date', 'product_id.stock_move_ids', 'theoretical_qty', 'product_uom_id.rounding')
    def _compute_outdated(self):
        quants_by_inventory = {inventory: inventory._get_quantities() for inventory in self.inventory_id}
        for line in self:
            quants = quants_by_inventory[line.inventory_id]
            if line.state == 'done' or not line.id:
                line.outdated = False
                continue
            qty = quants.get((
                line.product_id.id,
                line.location_id.id,
                line.prod_lot_id.id,
                line.package_id.id,
                line.partner_id.id), 0
            )
            if float_compare(qty, line.theoretical_qty, precision_rounding=line.product_uom_id.rounding) != 0:
                line.outdated = True
            else:
                line.outdated = False

    def _search_outdated(self, operator, value):
        if operator != '=':
            if operator == '!=' and isinstance(value, bool):
                value = not value
            else:
                raise NotImplementedError()
        if not self.env.context.get('default_inventory_id'):
            raise NotImplementedError(_('Unsupported search on %s outside of an Inventory Adjustment', 'outdated'))
        lines = self.search([('inventory_id', '=', self.env.context.get('default_inventory_id'))])
        line_ids = lines.filtered(lambda line: line.outdated == value).ids
        return [('id', 'in', line_ids)]

    def _search_difference_qty(self, operator, value):
        if operator == '=':
            result = True
        elif operator == '!=':
            result = False
        else:
            raise NotImplementedError()
        if not self.env.context.get('default_inventory_id'):
            raise NotImplementedError(
                _('Unsupported search on %s outside of an Inventory Adjustment', 'difference_qty'))
        lines = self.search([('inventory_id', '=', self.env.context.get('default_inventory_id'))])
        line_ids = lines.filtered(
            lambda line: float_is_zero(line.difference_qty, line.product_id.uom_id.rounding) == result).ids
        return [('id', 'in', line_ids)]
