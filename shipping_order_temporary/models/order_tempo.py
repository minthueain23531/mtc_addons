from odoo import models, fields, api
from datetime import datetime,timedelta


class OrderTempo(models.Model):
    _name = 'order.tempo'
    _description = 'Temporary Order Storage'
    _inherit = ['mail.thread', 'mail.activity.mixin','report.helper.mixin']

    name = fields.Char(
        string='Reference',
        required=True,
        copy=False,
        readonly=True,
        default='New',
        tracking=True
    )
    type = fields.Selection([
        ('delivery', 'Delivery'),
        ('receipt', 'Receipt')
    ], string="Type", required=True, default='delivery', tracking=True)

    partner_id = fields.Many2one(
        'res.partner',
        required=True,
        tracking=True
    )
    address = fields.Char(tracking=True)
    date = fields.Date(default=fields.Date.context_today, tracking=True)
    purchase_order_id = fields.Many2one('purchase.order', string="Purchase Order", tracking=True)
    sale_order_id = fields.Many2one('sale.order', string="Sale Order", tracking=True)
    warehouse_id = fields.Many2one('stock.warehouse', string="Loading Location", tracking=True)
    car_no = fields.Char(string="Car No", tracking=True)
    line_ids = fields.One2many('order.tempo.line', 'tempo_id', string="Order Lines")
    state = fields.Selection([
        ('draft', 'Draft'),
        ('done', 'Done'),
        ('cancel', 'Cancelled')
    ], string="Status", default='draft', tracking=True)
    packing_list_id = fields.Many2one('packing.lists', string="Packing List", tracking=True)

    picking_code = fields.Selection(
        selection=[
            ('outgoing', 'Delivery Order'),
            ('incoming', 'Receipt')
        ],
        compute="_compute_picking_code",
        store=False
    )

    @api.depends('type')
    def _compute_picking_code(self):
        for rec in self:
            if rec.type == 'delivery':
                rec.picking_code = 'outgoing'
            elif rec.type == 'receipt':
                rec.picking_code = 'incoming'
            else:
                rec.picking_code = False

    picking_id = fields.Many2one(
        'stock.picking',
        string="Picking",
        domain="[('picking_type_id.code', '=', picking_code)]",  # <-- XML domain
        tracking=True
    )

    @api.onchange('sale_order_id')
    def _onchange_sale_order_id(self):
        if self.sale_order_id:

            # Clear existing lines
            self.line_ids = [(5, 0, 0)]

            line_vals = []
            for line in self.sale_order_id.order_line:
                line_vals.append((0, 0, {
                    'product_id': line.product_id.id,
                    'description': line.product_id.name,
                    'product_uom': line.product_uom,
                    'quantity': line.product_uom_qty,
                }))
            self.line_ids = line_vals

    def action_confirm(self):
        for rec in self:
            rec.state = 'done'

    def action_cancel(self):
        for rec in self:
            rec.state = 'cancel'

    @api.model_create_multi
    def create(self, vals_list):
        """
        Multi-record safe create method that generates a custom name
        for each record in the format WHYY-Mon-SEQ.
        """
        for vals in vals_list:
            if vals.get('name', 'New') == 'New':
                today = datetime.today()
                prefix = f"WH{today.strftime('%y-%b')}"
                seq = self.env['ir.sequence'].next_by_code('order.tempo') or '001'
                vals['name'] = f"{prefix}-{seq}"
        return super(OrderTempo, self).create(vals_list)

    # for report_py3o
    def get_print_time(self):
        utc_now = datetime.utcnow()
        real_time = utc_now + timedelta(hours=6, minutes=30)
        return real_time.strftime("%H:%M:%S")

    def get_total_qty(self):
        total_qty = 0.0
        for rec in self:
            for line in rec.line_ids:
                total_qty += line.quantity
        return total_qty


class OrderTempoLine(models.Model):
    _name = 'order.tempo.line'
    _description = 'Order Tempo Line'

    tempo_id = fields.Many2one('order.tempo', string="Order", ondelete='cascade')
    product_id = fields.Many2one('product.product', string="Product", required=True)
    description = fields.Char(string="Description")
    product_uom = fields.Many2one('uom.uom', string="Unit of Measure")
    quantity = fields.Float(string="Quantity", default=1.0)

    @api.onchange('product_id')
    def _onchange_product_id(self):
        if self.product_id:
            self.description = self.product_id.display_name
            self.product_uom = self.product_id.uom_id


