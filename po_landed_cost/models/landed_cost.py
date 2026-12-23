from collections import defaultdict

from odoo import api, fields, models, tools, _
from odoo.exceptions import UserError
from odoo.tools.float_utils import float_is_zero

SPLIT_METHOD = [
    ('equal', 'Equal'),
    ('by_quantity', 'By Quantity'),
    ('by_weight', 'By Weight'),
    ('by_volume', 'By Volume'),
]


class StockLandedCost(models.Model):
    _inherit = 'stock.landed.cost'

    filter_picking_ids = fields.Many2many('stock.picking', 'landed_pick_rel', 'pick_id', 'landed_cost_id', compute='compute_filter_picking_ids')
    direct_po_id = fields.Many2one('purchase.order', string="Direct PO")
    partner_id = fields.Many2one('res.partner', string="Vendor Name", related='direct_po_id.partner_id')
    move_currency_id = fields.Many2one(
        'res.currency',
        related='vendor_bill_id.currency_id',
        store=True,
        readonly=True
    )
    bill_amount = fields.Monetary(
        string='AP Amount',
        related='vendor_bill_id.amount_total',
        currency_field='currency_id',
        store=True
    )
    plan_cost = fields.Float(
        string='Plan Cost',
        compute='_compute_cost',
    )
    different_cost = fields.Float(string='Different Cost', compute='_compute_cost')

    @api.depends(
        'valuation_adjustment_lines.show_additional_landed_cost',
        'valuation_adjustment_lines.additional_landed_cost'
    )
    def _compute_cost(self):
        for record in self:
            lines = record.valuation_adjustment_lines
            record.plan_cost = lines[:1].show_additional_landed_cost if lines else 0.0
            record.different_cost = lines[:1].additional_landed_cost if lines else 0.0

    def compute_landed_cost(self):
        # Add Function-1
        self.check_add_compare_cost()

        # Overwrite Main Function
        AdjustementLines = self.env['stock.valuation.adjustment.lines']
        AdjustementLines.search([('cost_id', 'in', self.ids)]).unlink()

        towrite_dict = {}
        for cost in self.filtered(lambda cost: cost._get_targeted_move_ids()):
            cost = cost.with_company(cost.company_id)
            rounding = cost.currency_id.rounding
            total_qty = 0.0
            total_cost = 0.0
            total_weight = 0.0
            total_volume = 0.0
            total_line = 0.0
            all_val_line_values = cost.get_valuation_lines()
            for val_line_values in all_val_line_values:
                to_match_ids = None
                if val_line_values.get('move_id') and self.direct_po_id:
                    move_id = self.env['stock.move'].browse(int(val_line_values['move_id']))
                    purchase_line_id = move_id.purchase_line_id
                    if purchase_line_id:
                        to_match_ids = self.env['po.landed.cost'].search([('order_line_id', '=', purchase_line_id.id), ('order_id', '=', purchase_line_id.order_id.id)])

                cost_lines = self.env['stock.landed.cost.lines']
                if to_match_ids and self.direct_po_id:
                    rslt_cost_lines = cost.cost_lines.filtered(lambda x: x.po_landed_cost_id and x.po_landed_cost_id.id in to_match_ids.ids)
                    if rslt_cost_lines:
                        cost_lines = rslt_cost_lines
                if not self.direct_po_id:
                    cost_lines = cost.cost_lines
                # else:
                #     cost_lines = cost.cost_lines
                for cost_line in cost_lines:
                    val_line_values.update({'cost_id': cost.id, 'cost_line_id': cost_line.id})
                    self.env['stock.valuation.adjustment.lines'].create(val_line_values)
                total_qty += val_line_values.get('quantity', 0.0)
                total_weight += val_line_values.get('weight', 0.0)
                total_volume += val_line_values.get('volume', 0.0)

                former_cost = val_line_values.get('former_cost', 0.0)
                # round this because former_cost on the valuation lines is also rounded
                total_cost += cost.currency_id.round(former_cost)

                total_line += 1

            for line in cost.cost_lines:
                value_split = 0.0
                for valuation in cost.valuation_adjustment_lines:
                    value = 0.0
                    if valuation.cost_line_id and valuation.cost_line_id.id == line.id:
                        if line.split_method == 'by_quantity' and total_qty:
                            per_unit = (line.price_unit / total_qty)
                            value = valuation.quantity * per_unit
                        elif line.split_method == 'by_weight' and total_weight:
                            per_unit = (line.price_unit / total_weight)
                            value = valuation.weight * per_unit
                        elif line.split_method == 'by_volume' and total_volume:
                            per_unit = (line.price_unit / total_volume)
                            value = valuation.volume * per_unit
                        elif line.split_method == 'equal':
                            value = (line.price_unit / total_line)
                        elif line.split_method == 'by_current_cost_price' and total_cost:
                            per_unit = (line.price_unit / total_cost)
                            value = valuation.former_cost * per_unit
                        else:
                            value = (line.price_unit / total_line)

                        if rounding:
                            value = tools.float_round(value, precision_rounding=rounding, rounding_method='HALF-UP')
                            value_split += value

                        if valuation.id not in towrite_dict:
                            towrite_dict[valuation.id] = value
                        else:
                            towrite_dict[valuation.id] += value
                rounding_diff = cost.currency_id.round(line.price_unit - value_split)
                if not cost.currency_id.is_zero(rounding_diff) and towrite_dict:
                    towrite_dict[max(towrite_dict.keys())] += rounding_diff
        for key, value in towrite_dict.items():
            AdjustementLines.browse(key).write({'additional_landed_cost': value})

        # Add Function-2
        for valuation in self.valuation_adjustment_lines:
            valuation.show_additional_landed_cost = valuation.additional_landed_cost
        return True

    def check_add_compare_cost(self):
        for rec in self:
                if rec.cost_lines and rec.picking_ids:
                    lines = self.env['stock.landed.cost.lines']
                    for pick in rec.picking_ids:
                        lines += self.env['stock.landed.cost.lines'].search([('cost_id.picking_ids', 'in', pick.id), ('cost_id', '!=', rec.id), ('cost_id.direct_po_id', '!=', None)])

                    if lines:
                        for line in rec.cost_lines:
                            match_lines = lines.filtered(lambda x: x.product_id == line.product_id and (x.match_id == line or not x.match_id))
                            if match_lines:
                                line.price_unit = line.price_unit - sum(match_lines.mapped('price_unit'))
                                match_lines.set_compare(line.id)
                                rec.message_post(
                                    body=f"Compare With : {', '.join(match.cost_id.name for match in match_lines)}"
                                )

    # def compute_landed_cost(self):
    #     for rec in self:
    #         if rec.cost_lines and rec.picking_ids:
    #             lines = self.env['stock.landed.cost.lines']
    #             for pick in rec.picking_ids:
    #                 lines += self.env['stock.landed.cost.lines'].search([('cost_id.picking_ids', 'in', pick.id), ('cost_id', '!=', rec.id), ('cost_id.direct_po_id', '!=', None)])
    #
    #             if lines:
    #                 for line in rec.cost_lines:
    #                     match_lines = lines.filtered(lambda x: x.product_id == line.product_id and (x.match_id == line or not x.match_id))
    #                     if match_lines:
    #                         line.price_unit = line.price_unit - sum(match_lines.mapped('price_unit'))
    #                         match_lines.set_compare(line.id)
    #                         rec.message_post(
    #                             body=f"Compare With : {', '.join(match.cost_id.name for match in match_lines)}"
    #                         )
    #
    #     res = super(StockLandedCost, self).compute_landed_cost()
    #     for valuation in self.valuation_adjustment_lines:
    #         valuation.show_additional_landed_cost = valuation.additional_landed_cost
    #     return res

    def get_valuation_lines(self):
        lines = super().get_valuation_lines()

        for line in lines:
            if line.get('product_id') and line.get('move_id'):
                move = self.env['stock.move'].browse(int(line.get('move_id')))
                # line['quantity'] = move.product_uom._compute_quantity(
                #     move.quantity,
                #     move.product_id.uom_id,
                #     round=False,
                # )
                line['initial_landed_cost'] = sum(move._get_stock_valuation_layer_ids().filtered(lambda x: x.stock_landed_cost_id).mapped('value'))
                line['material_former_cost'] = sum(move._get_stock_valuation_layer_ids().filtered(lambda x: not x.stock_landed_cost_id).mapped('value'))
                line['quantity'] = move.product_uom._compute_quantity(move.quantity, move.product_id.uom_id,
                                                                      rounding_method='HALF-UP')
        return lines

    # Unfortunately, we had to override this function for the following reasons:
    # - `remaining_qty` comes from the valuation layer.
    # - For the `qty_out` calculation:
    #     qty_out = stock_move.quantity - remaining_qty
    # - The units of measure are not the same:
    #     - `stock_move.quantity` can be in any selected UoM.
    #     - `remaining_qty` is always in the base UoM.
    #   Therefore, the quantities are not directly comparable.
    # we changed this lines => 141,143
    def button_validate(self):
        self._check_can_validate()
        cost_without_adjusment_lines = self.filtered(lambda c: not c.valuation_adjustment_lines)
        if cost_without_adjusment_lines:
            cost_without_adjusment_lines.compute_landed_cost()
        if not self._check_sum():
            raise UserError(_('Cost and adjustments lines do not match. You should maybe recompute the landed costs.'))

        for cost in self:
            cost = cost.with_company(cost.company_id)
            move = self.env['account.move']
            move_vals = {
                'journal_id': cost.account_journal_id.id,
                'date': cost.date,
                'ref': cost.name,
                'line_ids': [],
                'move_type': 'entry',
            }
            valuation_layer_ids = []
            cost_to_add_byproduct = defaultdict(lambda: 0.0)
            cost_to_add_bylot = defaultdict(lambda: defaultdict(float))
            for line in cost.valuation_adjustment_lines.filtered(lambda line: line.move_id):
                remaining_qty = sum(line.move_id._get_stock_valuation_layer_ids().mapped('remaining_qty'))
                linked_layer = line.move_id._get_stock_valuation_layer_ids()

                # Prorate the value at what's still in stock
                move_qty = line.move_id.product_uom._compute_quantity(line.move_id.quantity, line.move_id.product_id.uom_id, rounding_method='HALF-UP')
                cost_to_add = (remaining_qty / move_qty) * line.additional_landed_cost
                product = line.move_id.product_id
                if not cost.company_id.currency_id.is_zero(cost_to_add):
                    vals_list = []
                    if line.move_id.product_id.lot_valuated:
                        for lot_id, sml in line.move_id.move_line_ids.grouped('lot_id').items():
                            if not lot_id.quantity_svl:
                                continue
                            lot_layer = linked_layer.filtered(lambda l: l.lot_id == lot_id)[:1]
                            value = cost_to_add * lot_id.quantity_svl / remaining_qty
                            if product.cost_method in ['average', 'fifo']:
                                cost_to_add_bylot[product][lot_id] += value
                            vals_list.append({
                                'value': value,
                                'unit_cost': 0,
                                'quantity': 0,
                                'remaining_qty': 0,
                                'stock_valuation_layer_id': lot_layer.id,
                                'description': cost.name,
                                'stock_move_id': line.move_id.id,
                                'product_id': line.move_id.product_id.id,
                                'stock_landed_cost_id': cost.id,
                                'company_id': cost.company_id.id,
                                'lot_id': lot_id.id,
                            })
                            lot_layer.remaining_value += value
                    else:
                        vals_list.append({
                            'value': cost_to_add,
                            'unit_cost': 0,
                            'quantity': 0,
                            'remaining_qty': 0,
                            'stock_valuation_layer_id': linked_layer[:1].id,
                            'description': cost.name,
                            'stock_move_id': line.move_id.id,
                            'product_id': line.move_id.product_id.id,
                            'stock_landed_cost_id': cost.id,
                            'company_id': cost.company_id.id,
                        })
                        linked_layer[:1].remaining_value += cost_to_add
                    valuation_layer = self.env['stock.valuation.layer'].create(vals_list)
                    valuation_layer_ids += valuation_layer.ids
                # Update the AVCO/FIFO
                if product.cost_method in ['average', 'fifo']:
                    cost_to_add_byproduct[product] += cost_to_add
                # Products with manual inventory valuation are ignored because they do not need to create journal entries.
                if product.valuation != "real_time":
                    continue
                # `remaining_qty` is negative if the move is out and delivered proudcts that were not
                # in stock.
                qty_out = 0
                if line.move_id._is_in():
                    qty_out = move_qty - remaining_qty
                elif line.move_id._is_out():
                    qty_out = move_qty
                move_vals['line_ids'] += line._create_accounting_entries(move, qty_out)
            # batch standard price computation avoid recompute quantity_svl at each iteration
            products = self.env['product.product'].browse(p.id for p in cost_to_add_byproduct.keys()).with_company(cost.company_id)
            for product in products:  # iterate on recordset to prefetch efficiently quantity_svl
                if not float_is_zero(product.quantity_svl, precision_rounding=product.uom_id.rounding):
                    product.sudo().with_context(disable_auto_svl=True).standard_price += cost_to_add_byproduct[product] / product.quantity_svl
                if product.lot_valuated:
                    for lot, value in cost_to_add_bylot[product].items():
                        if float_is_zero(lot.quantity_svl, precision_rounding=product.uom_id.rounding):
                            continue
                        lot.sudo().with_context(disable_auto_svl=True).standard_price += value / lot.quantity_svl

            move_vals['stock_valuation_layer_ids'] = [(6, None, valuation_layer_ids)]
            # We will only create the accounting entry when there are defined lines (the lines will be those linked to products of real_time valuation category).
            cost_vals = {'state': 'done'}
            if move_vals.get("line_ids"):
                move = move.create(move_vals)
                cost_vals.update({'account_move_id': move.id})
            cost.write(cost_vals)
            if cost.account_move_id:
                move._post()
            cost.reconcile_landed_cost()
            if cost.vendor_bill_id:
                cost.vendor_bill_id.is_landed_cost_validated = True
        return True

    # @api.depends('vendor_bill_id', 'vendor_bill_id.ref_po_id')
    def compute_filter_picking_ids(self):
        for rec in self:
            picking_ids = self.env['stock.picking']
            if rec.vendor_bill_id.ref_po_id:
                picking_ids = rec.vendor_bill_id.ref_po_id.picking_ids.filtered(lambda x: x.state == 'done')
            elif rec.direct_po_id:
                picking_ids = rec.direct_po_id.picking_ids.filtered(lambda x: x.state == 'done')
            else:
                picking_ids = picking_ids.search([('company_id', '=', rec.company_id.id), ('move_ids.stock_valuation_layer_ids', '!=', False)])
            rec.filter_picking_ids = [(6, 0, picking_ids.ids)]


class StockLandedCostLine(models.Model):
    _inherit = 'stock.landed.cost.lines'

    match_id = fields.Many2one('stock.landed.cost.lines')
    po_landed_cost_id = fields.Many2one('po.landed.cost', string="PO Landed Cost")

    def set_compare(self, match_id):
        for rec in self:
            rec.match_id = match_id

class AdjustmentLines(models.Model):
    _inherit = 'stock.valuation.adjustment.lines'

    material_former_cost = fields.Float(string="Material Original  Value")
    initial_landed_cost = fields.Float(string="Initial Landed Cost")
    show_additional_landed_cost = fields.Float(string="Additional Landed Cost")
    quantity = fields.Float(
        'Quantity', default=1.0,
        digits='Product Unit of Measure', required=True)


class POLandedCost(models.Model):
    _name = 'po.landed.cost'
    _description = 'PO Landed Cost'

    name = fields.Char('Name')
    product_id = fields.Many2one('product.product', string="Product", domain="[('landed_cost_ok', '=', True)]", required=True)
    account_id = fields.Many2one('account.account', string="Account", domain="[('deprecated', '=', False)]")
    split_method = fields.Selection(
        SPLIT_METHOD,
        string='Split Method',
        required=True,
        help="Equal: Cost will be equally divided.\n"
             "By Quantity: Cost will be divided according to product's quantity.\n"
             "By Current cost: Cost will be divided according to product's current cost.\n"
             "By Weight: Cost will be divided depending on its weight.\n"
             "By Volume: Cost will be divided depending on its volume.")
    price_unit = fields.Monetary('Cost', required=True)
    company_id = fields.Many2one('res.company', string="Company", required=True, default=lambda self: self.env.company)
    currency_id = fields.Many2one('res.currency', related='company_id.currency_id')
    order_id = fields.Many2one('purchase.order', string="PO ID")
    order_line_id = fields.Many2one('purchase.order.line', string="Specific Line", domain="[('order_id', '=', order_id)]")
    ref_id = fields.Integer('Ref ID')

    @api.constrains('order_id', 'ref_id')
    def set_ref_id(self):
        for rec in self:
            specific_id = rec.order_id.order_line.filtered(lambda x: x.ref_id == rec.ref_id)
            if specific_id:
                rec.order_line_id = specific_id[0].id

    @api.onchange('product_id')
    def onchange_product_id(self):
        # Set Default Data base on Product
        self.name = self.product_id.name or ''
        self.split_method = self.product_id.product_tmpl_id.split_method_landed_cost or self.split_method or 'equal'
        self.price_unit = self.product_id.standard_price or 0.0
        accounts_data = self.product_id.product_tmpl_id.get_product_accounts()
        self.account_id = accounts_data['stock_input']
