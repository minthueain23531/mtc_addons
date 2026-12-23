# -*- coding: utf-8 -*-
from odoo import _, api, fields, models
from odoo.exceptions import ValidationError, UserError
from odoo.tools.float_utils import float_compare
from odoo.addons.report_xlsx_helper.models.report_helper import ReportHelperMixin



class MaterialUsage(models.Model,ReportHelperMixin):
    _name = 'material.usage'
    # _inherit = ['innovix.approver.mixin']
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _description = 'Material Usage'

    def _get_default_usage_location_id(self):
        company_id = self.env.context.get('default_company_id') or self.env.company.id
        return self.env['stock.location'].search(
            [('usage_location', '=', True), ('company_id', 'in', [company_id, False])],
            limit=1
        ).id

    def _get_default_journal(self):
        company_id = self.env.context.get('default_company_id') or self.env.company.id
        return self.env['account.journal'].search(
            [('company_id', '=', company_id), ('type', '=', 'general'), ('is_usage', '=', True)],
            order='id desc', limit=1
        ).id

    name = fields.Char("Name", default=lambda self: _('New'), required=True, copy=False)
    company_id = fields.Many2one(
        'res.company',
        string='Company',
        default=lambda self: self.env.company,
        required=True,
        readonly=True,
        store=True
    )
    location_id = fields.Many2one('stock.location', "Source Location", domain="[('usage', '=', 'internal')]",
                                  required=True)
    usage_location_id = fields.Many2one(
        'stock.location',
        "Usage Location",
        default=_get_default_usage_location_id,
        domain="[('usage', '=', 'customer'), ('usage_location', '=', True)]",
        required=True,
        check_company=True
    )
    scheduled_date = fields.Datetime('Effective Date', default=fields.Datetime.now)
    date_done = fields.Datetime('Used Date')
    material_lines = fields.One2many('material.usage.line', 'material_id', string="Line", copy=True)
    remark = fields.Char("Remark")
    state = fields.Selection([
        ('draft', 'Draft'),
        ('approved_1', 'Approved I'),
        ('approved_2', 'Approved II'),
        ('done', 'Done'),
        ('cancel', 'Cancelled'),
    ], string='Status', default='draft', copy=False, index=True, readonly=True, store=True)
    journal_id = fields.Many2one(
        'account.journal',
        required=True,
        string="Journal",
        domain="[('type', '=', 'general'), ('is_usage', '=', True)]",
        default=_get_default_journal,
        help="Usage Journal where to create the entry.",
        check_company=True
    )
    usage_type_id = fields.Many2one('usage.type',string='Usage Type')
    sap_no_ref = fields.Char(string="SAP No Reference")


    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('name', _('New')) == _('New'):
                vals['name'] = self.env['ir.sequence'].next_by_code('material.usage.seq')
        return super().create(vals_list)

    def action_confirm(self):
        for usage in self:
            # insufficient_products = ', '.join(
            #     usage.material_lines.filtered(lambda x: x.usage_qty > x.available_qty).mapped('product_id.name'))
            # if insufficient_products:
            #     raise ValidationError(_(
            #         "You need to have sufficient quantity of the product(s):\n"
            #         "%s\n"
            #         "Please check the available quantity of the stock."
            #     ) % insufficient_products)
            if not usage.material_lines:
                raise UserError(_('You do not use any product.'))
            usage.material_lines.do_usage()
            usage.write({'state': 'done', 'date_done': fields.Datetime.now()})

    def action_cancel(self):
        for usage in self:
            usage.state = 'cancel'

    def action_draft(self):
        for usage in self:
            usage.state = 'draft'

    def unlink(self):
        if self.filtered(lambda x: x.state == 'done'):
            raise UserError(_('You cannot delete a done usage record.'))
        return super().unlink()

    def action_view_related_move_lines(self):
        self.ensure_one()
        domain = [('move_id', 'in', self.material_lines.stock_move_ids.ids)]
        action = {
            'name': _('Product Moves'),
            'type': 'ir.actions.act_window',
            'res_model': 'stock.move.line',
            'view_type': 'list',
            'view_mode': 'list,form',
            'domain': domain,
        }
        return action

    def action_view_related_accounting_entries(self):
        self.ensure_one()
        domain = [('stock_move_id', 'in', self.material_lines.stock_move_ids.ids)]
        action = {
            'name': _('Accounting Entries'),
            'type': 'ir.actions.act_window',
            'res_model': 'account.move',
            'view_type': 'list',
            'view_mode': 'list,form',
            'domain': domain,
        }
        return action

    # def _action_approve(self, level=1):
    #     res = super(MaterialUsage, self)._action_approve(level)
    #     self.state = f'approved_{level}'
    #     return res

    def get_total_qty(self):
        total_qty = 0.0
        for rec in self:
            for line in rec.material_lines:
                total_qty += line.usage_qty
        return total_qty


class MaterialUsageLine(models.Model):
    _name = 'material.usage.line'
    _description = 'Material Usage Line'

    name = fields.Char("Description")
    product_id = fields.Many2one('product.product', string="Product", domain=[('type', '!=', 'service')], required=True)
    product_code = fields.Char(
        string="Product Code",
        related='product_id.default_code',
        store=True
    )
    material_id = fields.Many2one('material.usage', required=True, ondelete='cascade', index=True)
    company_id = fields.Many2one('res.company', string='Company', default=lambda self: self.env.company, required=True,
                                 readonly=True, store=True)
    location_id = fields.Many2one('stock.location', string="Source Location", related='material_id.location_id')
    usage_location_id = fields.Many2one('stock.location', string="Usage Location",
                                        related='material_id.usage_location_id')
    account_id = fields.Many2one('account.account', string="Account")
    analytic_account_id = fields.Many2one('account.analytic.account', string="Analytic Account")
    usage_qty = fields.Float("Qty", default=1)
    available_qty = fields.Float("Available", compute='_compute_product_available_qty', store=True, compute_sudo=True)
    uom_id = fields.Many2one('uom.uom', string="Unit of Measure", required=True)
    product_uom_id = fields.Many2one('uom.uom', string='Product UOM', related='product_id.uom_id')
    uom_category_id = fields.Many2one('uom.category', string='Product UOM Category',
                                      related='product_id.uom_id.category_id')
    lot_id = fields.Many2one('stock.lot', 'Lot/Serial Number',
                             domain="[('product_id', '=', product_id)]",
                             check_company=True, copy=False)
    # ('company_id', '=', company_id)
    need_lots = fields.Boolean('Need Lot/Serial', compute='_compute_need_lot', readonly=True, store=True)
    stock_move_ids = fields.One2many('stock.move', 'usage_line_id')
    remark = fields.Char("Remark")

    _sql_constraints = [
        ('check_usage_qty', 'CHECK(usage_qty > 0)', 'The quantity of a product should be greater than 0.')
    ]

    @api.depends('product_id.tracking')
    def _compute_need_lot(self):
        for record in self:
            record.need_lots = record.product_id.tracking != 'none'

    @api.depends('product_id', 'uom_id', 'location_id', 'lot_id')
    def _compute_product_available_qty(self):
        for record in self:
            # Only compute if this is a new record (not yet saved) or if available_qty is not set
            if not record.id or record.available_qty == 0:
                record.available_qty = 0
                if record.product_id and record.uom_id and record.location_id:
                    available_qty = self.env['stock.quant']._get_available_quantity(
                        record.product_id, record.location_id, record.lot_id
                    )
                    record.available_qty = available_qty

    @api.onchange('product_id')
    def onchange_product_id(self):
        if self.product_id:
            self.uom_id = self.product_id.uom_id.id
            self.name = self.product_id.name

    @api.onchange('lot_id')
    def onchange_lot_id(self):
        if self.product_id.tracking == 'serial' and self.usage_qty != 1:
            self.usage_qty = 1

    @api.onchange('usage_qty', 'uom_id')
    def _onchange_usage_qty(self):
        if self.usage_qty and self.product_id.tracking == 'serial':
            usage_qty = self.uom_id._compute_quantity(self.usage_qty, self.product_id.uom_id, rounding_method='HALF-UP')
            if float_compare(usage_qty, 1.0, 1.0) != 0:
                return {
                    'warning': {
                        'title': _('Warning'),
                        'message': _(
                            'You can only process 1.0 %s of products with unique serial number.' % self.product_id.uom_id.name)
                    }
                }

    def _prepare_move_values(self):
        self.ensure_one()
        return {
            'name': self.name,
            'origin': self.material_id.name or self.name,
            'company_id': self.company_id.id,
            'product_id': self.product_id.id,
            'product_uom': self.uom_id.id,
            'state': 'draft',
            'product_uom_qty': self.usage_qty,
            'location_id': self.location_id.id,
            'location_dest_id': self.usage_location_id.id,
            'usage_line_id': self.id,
            'move_line_ids': [(0, 0, {
                'product_id': self.product_id.id,
                'product_uom_id': self.uom_id.id,
                'quantity': self.usage_qty,
                'location_id': self.location_id.id,
                'location_dest_id': self.usage_location_id.id,
                'lot_id': self.lot_id.id if self.lot_id else False,
            })],
        }

    @api.constrains('usage_qty', 'base_qty', 'state')
    def check_available(self):
        for rec in self:
            usage_qty = rec.uom_id._compute_quantity(rec.usage_qty, rec.product_id.uom_id, rounding_method='HALF-UP')
            if usage_qty > rec.available_qty:
                raise ValidationError('Insufficient Stock Balance for %s' % rec.product_id.name)

    def do_usage(self):
        precision = self.env['decimal.precision'].precision_get('Product Unit of Measure')
        for line in self:
            usage_qty = line.uom_id._compute_quantity(line.usage_qty, line.product_id.uom_id, rounding_method='HALF-UP')
            if float_compare(line.available_qty, usage_qty, precision_digits=precision) >= 0:
                move = self.env['stock.move'].create(line._prepare_move_values())
                move._action_confirm()
                move.picked = True
                move._action_done()
            else:
                raise ValidationError(_(
                    "You cannot consume more than the available quantity for product: %s" % line.product_id.display_name
                ))
