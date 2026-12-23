# -*- coding: utf-8 -*-
from odoo import models, fields, api, _
from odoo.exceptions import ValidationError, UserError


class TransportationCharges(models.Model):
    _name = 'transportation.charges'
    _description = 'Transportation Charges'
    _inherit = ['mail.thread']

    name = fields.Char(string="Reference", default=lambda self: _('New'))
    packing_lists_id = fields.Many2one('packing.lists', string='Packing List', ondelete='cascade', readonly=True)
    date = fields.Date(string='Date', default=fields.Date.today())
    partner_id = fields.Many2one('res.partner', string='Vendor', related='packing_lists_id.partner_id', store=True,
                                 readonly=True)
    company_id = fields.Many2one('res.company', string='Company', default=lambda self: self.env.company)
    warehouse_id = fields.Many2one('stock.warehouse', string="Warehouse")
    location_id = fields.Many2one('stock.location', string="Source Location",
                                  related='partner_id.property_stock_customer', store=True)
    location_dest_id = fields.Many2one('stock.location', string="Destination Warehouse", store=True)
    state = fields.Selection([
        ('draft', 'Draft'),
        ('done', 'Done'),
        ('cancel', 'Cancelled')],
        string='Status', default='draft', tracking=True)
    tc_line_ids = fields.One2many('transportation.charges.line', 'tc_id', string='TC Lines')
    picking_count = fields.Integer(string='Pickings', compute='_compute_picking_count')
    purchase_id = fields.Many2one('purchase.order', string="Reference No.", store=True, readonly=True)
    scheduled_date = fields.Datetime(string='Scheduled Date', default=fields.Datetime.now)
    is_return = fields.Boolean(string="Is Return TC", default=False, tracking=True)

    @api.model
    def create(self, vals):
        if vals.get('name', _('New')) == _('New'):
            sequence_code = 'transportation.charges.return' if vals.get('is_return') else 'transportation.charges'
            vals['name'] = self.env['ir.sequence'].next_by_code(sequence_code) or _('New')
        return super(TransportationCharges, self).create(vals)

    def _compute_picking_count(self):
        for rec in self:
            rec.picking_count = self.env['stock.picking'].search_count([('transportation_charges_id', '=', rec.id)])

    def action_view_picking(self):
        return {
            "type": "ir.actions.act_window",
            "res_model": "stock.picking",
            "domain": [('transportation_charges_id', '=', self.id)],
            "name": _("Pickings"),
            'view_mode': 'list,form',
        }

    def action_confirm(self):
        for rec in self:
            if not rec.tc_line_ids:
                raise UserError(_('Please add some items before confirming.'))
            rec.write({'state': 'done'})
        return True

    def action_cancel(self):
        for rec in self:
            if rec.state == 'done':
                raise UserError(_('Completed Transportation charges cannot be cancelled.'))
            rec.write({'state': 'cancel'})
        return True

    def action_draft(self):
        for rec in self:
            if rec.state != 'cancel':
                raise UserError(_('Only cancelled transportation charges can be reset to draft.'))
            rec.write({'state': 'draft'})
        return True

    def action_create_picking(self):
        self.ensure_one()
        if self.state != 'done':
            raise UserError(_('Only done transportation charges can create picking.'))
        if not self.tc_line_ids:
            raise UserError(_('Please add some items before creating a picking.'))

        picking_type = self.env['stock.picking.type'].search([
            ('code', '=', 'outgoing'),
            ('warehouse_id', '=', self.warehouse_id.id)
        ], limit=1)

        if not picking_type:
            raise UserError(_('No picking type found for this warehouse.'))

        picking_vals = {
            'partner_id': self.partner_id.id,
            'picking_type_id': picking_type.id,
            'location_id': self.location_id.id,
            'location_dest_id': self.location_dest_id.id,
            'scheduled_date': self.scheduled_date,
            'origin': self.name,
            'transportation_charges_id': self.id,
            'purchase_id': self.purchase_id.id,
            'move_ids_without_package': [(0, 0, {
                'name': line.product_id.name,
                'product_id': line.product_id.id,
                'product_uom_qty': line.tc_qty,
                'product_uom': line.uom_id.id,
                'location_id': self.location_id.id,
                'location_dest_id': self.location_dest_id.id,
                'purchase_line_id': line.purchase_line_id.id,
            }) for line in self.tc_line_ids if line.tc_qty > 0]
        }

        picking = self.env['stock.picking'].create(picking_vals)

        # Confirm picking
        picking.action_confirm()
        picking.action_assign()

        if not picking.check_ids:
            picking.move_ids._create_quality_checks()

            # If still no checks, try alternative method
        if not picking.check_ids:

            # Get all products in the picking
            products = picking.move_ids.mapped('product_id')

            # Find all relevant quality points
            quality_points = self.env['quality.point'].search([
                # '|',
                # ('picking_type_ids', '=', False),
                # ('picking_type_ids', '=', picking.picking_type_id.id),
                '|',
                ('product_ids', '=', False),
                ('product_ids', 'in', products.ids),
                ('company_id', 'in', [False, picking.company_id.id]),
            ])

            # Create checks for each quality point
            for point in quality_points:
                for product in products:
                    if not point.product_ids or product in point.product_ids:
                        self.env['quality.check'].create({
                            'point_id': point.id,
                            'picking_id': picking.id,
                            'product_id': product.id,
                            'team_id': point.team_id.id,
                        })

        # if picking.check_ids:
        #     return picking.action_open_quality_check_picking()

        self.purchase_id.write({'state': 'done'})

        return {
            'name': _('Stock Picking'),
            'type': 'ir.actions.act_window',
            'view_mode': 'form',
            'res_model': 'stock.picking',
            'res_id': picking.id,
            'target': 'current',
        }

    @api.model
    def create(self, vals):
        if vals.get('name', _('New')) == _('New'):
            vals['name'] = self.env['ir.sequence'].next_by_code('transportation.charges') or _('New')
        return super(TransportationCharges, self).create(vals)


class TransportationChargesLine(models.Model):
    _name = 'transportation.charges.line'
    _description = 'Transportation Charges Line'

    tc_id = fields.Many2one('transportation.charges', string='TC Reference', ondelete='cascade')
    packing_lists_line_id = fields.Many2one('packing.lists.line', string='Packing List Line')
    product_id = fields.Many2one('product.product', string='Product', related='packing_lists_line_id.product_id',
                                 store=True)
    uom_id = fields.Many2one('uom.uom', string='UOM', store=True)
    po_qty = fields.Float(string='PO Qty', store=True)
    packed_qty = fields.Float(string='Packed Qty', store=True, readonly=True)
    purchase_order_id = fields.Many2one('purchase.order', string='Reference No',
                                        domain="[('partner_id','=',partner_id)]")
    tc_qty = fields.Float(string='TC Qty')
    remark = fields.Char(string='Remark')
    purchase_line_id = fields.Many2one('purchase.order.line', string='Purchase Line Id')

    # Additional fields from packing list line
    coil_no = fields.Char(string="Coil No", store=True)
    product_description = fields.Char(string="Product Description", store=True)
    color = fields.Char(string="Color", store=True)
    size = fields.Char(string="Size", store=True)
    net_weight = fields.Float(string="Net Weight", store=True)
    gross_weight = fields.Float(string="Gross Weight", store=True)
    length = fields.Float(string="Length", store=True)
    m_ton = fields.Float(string="M/TON", store=True)
    kgs_m = fields.Float(string="KGS/M", store=True)
    coil = fields.Float(string="COIL", store=True)
