# -*- coding: utf-8 -*-
from collections import defaultdict

from odoo import Command, api, fields, models, _
from odoo.exceptions import UserError
from odoo.tools.float_utils import float_is_zero


class LcPostedCorrection(models.Model):
    _name = 'lc.posted.correction'
    _description = 'Posted Landed Cost Correction'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'date desc, id desc'

    name = fields.Char(default=lambda self: _('New'), copy=False, readonly=True, tracking=True)
    date = fields.Date(default=fields.Date.context_today, required=True, tracking=True)
    state = fields.Selection([
        ('draft', 'Draft'),
        ('prepared', 'Prepared'),
        ('done', 'Done'),
    ], default='draft', required=True, readonly=True, copy=False, tracking=True)
    landed_cost_id = fields.Many2one(
        'stock.landed.cost',
        string='Posted Landed Cost',
        required=True,
        domain=[('state', '=', 'done')],
        check_company=True,
        tracking=True,
    )
    company_id = fields.Many2one('res.company', required=True, default=lambda self: self.env.company, tracking=True)
    currency_id = fields.Many2one('res.currency', related='company_id.currency_id', readonly=True)
    journal_id = fields.Many2one(
        'account.journal',
        required=True,
        default=lambda self: self._default_journal_id(),
        domain=[('type', '=', 'general')],
        check_company=True,
        tracking=True,
    )
    line_ids = fields.One2many('lc.posted.correction.line', 'correction_id', copy=False)
    account_move_id = fields.Many2one('account.move', readonly=True, copy=False, tracking=True)
    stock_valuation_layer_ids = fields.One2many('stock.valuation.layer', 'lc_posted_correction_id', readonly=True)
    total_correction_value = fields.Monetary(compute='_compute_totals', store=True, tracking=True)
    absolute_correction_value = fields.Monetary(compute='_compute_totals', store=True, tracking=True)
    notes = fields.Text(tracking=True)

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('name', _('New')) == _('New'):
                vals['name'] = self.env['ir.sequence'].next_by_code('lc.posted.correction') or _('New')
        return super().create(vals_list)

    def _default_journal_id(self):
        ProductCategory = self.env['product.category']
        return self.env.company.lc_journal_id or ProductCategory._fields['property_stock_journal'].get_company_dependent_fallback(ProductCategory)

    @api.depends('line_ids.correction_value')
    def _compute_totals(self):
        for correction in self:
            correction.total_correction_value = sum(correction.line_ids.mapped('correction_value'))
            correction.absolute_correction_value = sum(abs(value) for value in correction.line_ids.mapped('correction_value'))

    @api.onchange('landed_cost_id')
    def _onchange_landed_cost_id(self):
        for correction in self:
            if correction.landed_cost_id:
                correction.company_id = correction.landed_cost_id.company_id
                correction.journal_id = correction.landed_cost_id.account_journal_id or correction._default_journal_id()

    def action_submit(self):
        for correction in self:
            correction._check_can_prepare()
            line_vals = correction._prepare_correction_line_vals(correction.landed_cost_id, correction.company_id)
            if not line_vals:
                raise UserError(_('There is no correction line to prepare for this posted landed cost.'))
            correction.line_ids.unlink()
            correction.write({
                'line_ids': [Command.create(vals) for vals in line_vals],
                'state': 'prepared',
            })
        return True

    @api.model
    def _auto_prepare_from_landed_cost(self, landed_cost):
        if landed_cost.state != 'done':
            return self.browse()
        existing = self.search([
            ('landed_cost_id', '=', landed_cost.id),
            ('state', 'in', ['prepared', 'done']),
        ], limit=1)
        if existing:
            return existing
        company = landed_cost.company_id
        line_vals = self._prepare_correction_line_vals(landed_cost, company)
        absolute_value = sum(abs(vals['correction_value']) for vals in line_vals)
        if not line_vals or company.currency_id.is_zero(absolute_value):
            return self.browse()

        correction = self.create({
            'date': landed_cost.date or fields.Date.context_today(self),
            'landed_cost_id': landed_cost.id,
            'company_id': company.id,
            'journal_id': (landed_cost.account_journal_id or self._default_journal_id()).id,
            'notes': _('Automatically prepared after validating landed cost %s.') % landed_cost.display_name,
            'line_ids': [Command.create(vals) for vals in line_vals],
        })
        correction.state = 'prepared'
        correction._notify_auto_prepared_users()
        return correction

    def _notify_auto_prepared_users(self):
        group = self.env.ref('lc_posted_landed_cost_correction.group_lc_posted_correction_notify', raise_if_not_found=False)
        if not group:
            return
        for correction in self:
            partners = group.users.filtered(lambda user: user.active).mapped('partner_id')
            if not partners:
                continue
            body = _(
                'LC & COGS Adjustment %(correction)s was automatically prepared from posted landed cost %(landed_cost)s. Please review and validate it if the adjustment is correct.',
                correction=correction.display_name,
                landed_cost=correction.landed_cost_id.display_name,
            )
            correction.message_subscribe(partner_ids=partners.ids)
            correction.message_post(
                body=body,
                message_type='comment',
                subtype_xmlid='mail.mt_comment',
            )
            # correction.message_notify(
            #     body=body,
            #     subject=_('Landed Cost Correction Prepared: %s') % correction.display_name,
            #     partner_ids=partners.ids,
            #     model=correction._name,
            #     res_id=correction.id,
            #     subtype_xmlid='mail.mt_note',
            # )
            # to sent correction notification to users.
            url = f"/web#id={correction.id}&model=lc.posted.correction&view_type=form"
            for user in group.users:
                user.notify_info(
                    title="LC & COGS Adjustment Notice",
                    message=(
                        "A new request is waiting for your action. "
                        "Kindly review and proceed.<br/>"
                        f"<a href='{url}' target='_blank'>ðŸ‘‰ Open Record</a>"
                    ),
                    sticky=False,
                )

    def action_validate(self):
        for correction in self:
            correction._check_can_validate()
            correction._create_correction_entries()
            correction.state = 'done'
        return True

    def action_view_journal_entry(self):
        self.ensure_one()
        if not self.account_move_id:
            return False
        return {
            'type': 'ir.actions.act_window',
            'res_model': 'account.move',
            'view_mode': 'form',
            'res_id': self.account_move_id.id,
        }

    def action_view_stock_valuation_layers(self):
        self.ensure_one()
        action = self.env['ir.actions.actions']._for_xml_id('stock_account.stock_valuation_layer_action')
        return dict(action, domain=[('id', 'in', self.stock_valuation_layer_ids.ids)])

    def _check_can_prepare(self):
        self.ensure_one()
        if self.state != 'draft':
            raise UserError(_('Only draft corrections can be submitted.'))
        if self.landed_cost_id.state != 'done':
            raise UserError(_('Please select a posted landed cost.'))
        existing = self.search([
            ('id', '!=', self.id),
            ('landed_cost_id', '=', self.landed_cost_id.id),
            ('state', 'in', ['prepared', 'done']),
        ], limit=1)
        if existing:
            raise UserError(_('A prepared or posted correction already exists for this landed cost: %s') % existing.display_name)

    def _check_can_validate(self):
        self.ensure_one()
        if self.state != 'prepared':
            raise UserError(_('Only prepared corrections can be validated.'))
        if not self.line_ids:
            raise UserError(_('Please submit the correction before validation.'))
        if self.currency_id.is_zero(self.absolute_correction_value):
            raise UserError(_('All correction values are zero. Nothing to post.'))
        for line in self.line_ids:
            if line.currency_id.is_zero(line.correction_value):
                continue
            if not line.stock_valuation_account_id or not line.cogs_account_id:
                raise UserError(_('Please configure accounts for product %s.') % line.product_id.display_name)

    @api.model
    def _prepare_correction_line_vals(self, landed_cost, company):
        currency = company.currency_id
        line_vals_list = []
        for valuation_line in landed_cost.valuation_adjustment_lines.filtered(lambda line: line.move_id and line.move_id._is_in()):
            move = valuation_line.move_id
            product = move.product_id
            if product.valuation != 'real_time':
                continue
            move_qty = move.product_uom._compute_quantity(move.quantity, product.uom_id, rounding_method='HALF-UP')
            if float_is_zero(move_qty, precision_rounding=product.uom_id.rounding):
                continue
            unit_landed_cost = valuation_line.additional_landed_cost / move_qty
            accounts = product.product_tmpl_id.get_product_accounts()
            stock_account = accounts.get('stock_valuation')
            cogs_account = accounts.get('stock_output') or accounts.get('expense')
            for lot, grn_qty, default_remaining_qty in self._get_move_qty_parts(move, company):
                closing_qty = self._get_closing_qty(product, move.location_dest_id, company, lot)
                closing_qty = max(0.0, min(grn_qty, closing_qty))
                difference_qty = closing_qty - default_remaining_qty
                correction_value = currency.round(difference_qty * unit_landed_cost)
                line_vals_list.append({
                    'valuation_adjustment_line_id': valuation_line.id,
                    'landed_cost_id': landed_cost.id,
                    'move_id': move.id,
                    'picking_id': move.picking_id.id,
                    'product_id': product.id,
                    'location_id': move.location_dest_id.id,
                    'lot_id': lot.id if lot else False,
                    'grn_qty': grn_qty,
                    'default_remaining_qty': default_remaining_qty,
                    'closing_qty': closing_qty,
                    'difference_qty': difference_qty,
                    'additional_landed_cost': valuation_line.additional_landed_cost,
                    'unit_landed_cost': unit_landed_cost,
                    'correction_value': correction_value,
                    'stock_valuation_account_id': stock_account.id if stock_account else False,
                    'cogs_account_id': cogs_account.id if cogs_account else False,
                    'company_id': company.id,
                })
        return line_vals_list

    @api.model
    def _get_move_qty_parts(self, move, company):
        product = move.product_id
        layers = move._get_stock_valuation_layer_ids().filtered(lambda layer: layer.company_id == company)
        lot_move_lines = move.move_line_ids.filtered('lot_id')
        if product.lot_valuated and lot_move_lines:
            parts = []
            remaining_pool = sum(layers.mapped('remaining_qty'))
            for lot, move_lines in lot_move_lines.grouped('lot_id').items():
                grn_qty = sum(
                    ml.product_uom_id._compute_quantity(ml.quantity, product.uom_id, rounding_method='HALF-UP')
                    for ml in move_lines
                )
                lot_layers = layers.filtered(lambda layer: layer.lot_id == lot)
                if lot_layers:
                    default_remaining_qty = sum(lot_layers.mapped('remaining_qty'))
                else:
                    default_remaining_qty = min(grn_qty, max(0.0, remaining_pool))
                    remaining_pool -= default_remaining_qty
                parts.append((lot, grn_qty, default_remaining_qty))
            return parts
        move_qty = move.product_uom._compute_quantity(move.quantity, product.uom_id, rounding_method='HALF-UP')
        return [(False, move_qty, sum(layers.mapped('remaining_qty')))]

    @api.model
    def _get_closing_qty(self, product, location, company, lot=False):
        domain = [
            ('product_id', '=', product.id),
            ('location_id', 'child_of', location.id),
            ('company_id', 'in', [False, company.id]),
        ]
        if lot:
            domain.append(('lot_id', '=', lot.id))
        grouped_qty = self.env['stock.quant'].sudo()._read_group(domain, aggregates=['quantity:sum'])
        return grouped_qty[0][0] if grouped_qty else 0.0

    def _create_correction_entries(self):
        self.ensure_one()
        svl_vals = []
        move_line_vals = []
        description = _('LC & COGS Adjustment: %s') % self.name
        product_value_to_add = defaultdict(float)
        lot_value_to_add = defaultdict(lambda: defaultdict(float))

        for line in self.line_ids.filtered(lambda line: not line.currency_id.is_zero(line.correction_value)):
            value = line.correction_value
            svl_vals.append({
                'company_id': self.company_id.id,
                'product_id': line.product_id.id,
                'description': description,
                'value': value,
                'unit_cost': 0,
                'quantity': 0,
                'remaining_qty': 0,
                'stock_move_id': line.move_id.id,
                'stock_landed_cost_id': self.landed_cost_id.id,
                'lc_posted_correction_id': self.id,
                'lot_id': line.lot_id.id if line.lot_id else False,
            })
            product_value_to_add[line.product_id] += value
            if line.lot_id:
                lot_value_to_add[line.product_id][line.lot_id] += value

            base_line = {
                'name': _('%(correction)s - %(product)s') % {
                    'correction': self.name,
                    'product': line.product_id.display_name,
                },
                'product_id': line.product_id.id,
                'quantity': 0,
            }
            stock_line = dict(base_line, account_id=line.stock_valuation_account_id.id)
            cogs_line = dict(base_line, account_id=line.cogs_account_id.id)
            if value > 0:
                stock_line['debit'] = abs(value)
                cogs_line['credit'] = abs(value)
            else:
                stock_line['credit'] = abs(value)
                cogs_line['debit'] = abs(value)
            move_line_vals += [(0, 0, stock_line), (0, 0, cogs_line)]

        svls = self.env['stock.valuation.layer'].sudo().create(svl_vals)
        move = self.env['account.move'].create({
            'journal_id': self.journal_id.id,
            'date': self.date,
            'ref': self.name,
            'move_type': 'entry',
            'stock_valuation_layer_ids': [(6, None, svls.ids)],
            'line_ids': move_line_vals,
        })
        move._post()
        self.write({'account_move_id': move.id})
        self._update_product_costs(product_value_to_add, lot_value_to_add)

    def _update_product_costs(self, product_value_to_add, lot_value_to_add):
        for product, value in product_value_to_add.items():
            product = product.with_company(self.company_id)
            if product.cost_method not in ['average', 'fifo']:
                continue
            if not float_is_zero(product.quantity_svl, precision_rounding=product.uom_id.rounding):
                product.sudo().with_context(disable_auto_svl=True).standard_price += value / product.quantity_svl
            if product.lot_valuated:
                for lot, lot_value in lot_value_to_add[product].items():
                    if float_is_zero(lot.quantity_svl, precision_rounding=product.uom_id.rounding):
                        continue
                    lot.sudo().with_context(disable_auto_svl=True).standard_price += lot_value / lot.quantity_svl


class LcPostedCorrectionLine(models.Model):
    _name = 'lc.posted.correction.line'
    _description = 'Posted Landed Cost Correction Line'
    _order = 'correction_id, id'

    correction_id = fields.Many2one('lc.posted.correction', required=True, ondelete='cascade')
    landed_cost_id = fields.Many2one('stock.landed.cost', readonly=True)
    valuation_adjustment_line_id = fields.Many2one('stock.valuation.adjustment.lines', readonly=True)
    move_id = fields.Many2one('stock.move', readonly=True)
    picking_id = fields.Many2one('stock.picking', readonly=True)
    product_id = fields.Many2one('product.product', readonly=True)
    location_id = fields.Many2one('stock.location', readonly=True)
    lot_id = fields.Many2one('stock.lot', readonly=True)
    grn_qty = fields.Float(readonly=True, digits='Product Unit of Measure')
    default_remaining_qty = fields.Float(readonly=True, digits='Product Unit of Measure')
    closing_qty = fields.Float(readonly=True, digits='Product Unit of Measure')
    difference_qty = fields.Float(readonly=True, digits='Product Unit of Measure')
    additional_landed_cost = fields.Monetary(readonly=True)
    unit_landed_cost = fields.Monetary(readonly=True)
    correction_value = fields.Monetary(readonly=True)
    stock_valuation_account_id = fields.Many2one('account.account', domain=[('deprecated', '=', False)])
    cogs_account_id = fields.Many2one('account.account', string='COGS Account', domain=[('deprecated', '=', False)])
    company_id = fields.Many2one('res.company', required=True)
    currency_id = fields.Many2one('res.currency', related='company_id.currency_id', readonly=True)

class StockValuationLayer(models.Model):
    _inherit = 'stock.valuation.layer'

    lc_posted_correction_id = fields.Many2one(
        'lc.posted.correction',
        string='Landed Cost Correction',
        readonly=True,
        check_company=True,
        index=True,
    )

class StockLandedCost(models.Model):
    _inherit = 'stock.landed.cost'

    lc_posted_correction_ids = fields.One2many(
        'lc.posted.correction',
        'landed_cost_id',
        string='Landed Cost Corrections',
        readonly=True,
    )
    lc_posted_correction_count = fields.Integer(
        string='Landed Cost Correction Count',
        compute='_compute_lc_posted_correction_count',
    )

    def _compute_lc_posted_correction_count(self):
        grouped_data = self.env['lc.posted.correction']._read_group(
            [('landed_cost_id', 'in', self.ids)],
            groupby=['landed_cost_id'],
            aggregates=['__count'],
        )
        count_by_landed_cost = {landed_cost.id: count for landed_cost, count in grouped_data}
        for landed_cost in self:
            landed_cost.lc_posted_correction_count = count_by_landed_cost.get(landed_cost.id, 0)

    def button_validate(self):
        res = super().button_validate()
        Correction = self.env['lc.posted.correction'].sudo()
        for landed_cost in self.filtered(lambda cost: cost.state == 'done'):
            Correction._auto_prepare_from_landed_cost(landed_cost)
        return res

    def action_view_lc_posted_corrections(self):
        self.ensure_one()
        action = self.env['ir.actions.actions']._for_xml_id('lc_posted_landed_cost_correction.action_lc_posted_correction')
        return dict(action, domain=[('landed_cost_id', '=', self.id)], context={'default_landed_cost_id': self.id})