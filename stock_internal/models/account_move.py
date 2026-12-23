from odoo import api, fields, models


class AccountMove(models.Model):
    _inherit = 'account.move'

    landed_costs_ids = fields.One2many('stock.landed.cost', 'vendor_bill_id', string='Landed Costs')
    landed_costs_visible = fields.Boolean(compute='_compute_landed_costs_visible')
    order_type_id = fields.Many2one('order.type', string='Order Type', readonly=True)
    purchase_total_landed_cost = fields.Monetary(
        related='invoice_line_ids.purchase_line_id.order_id.total_landed_cost',
        string="Purchase Total Landed Cost",
        store=True,
        readonly=True,
    )
    show_button_create_landed_costs = fields.Boolean(
        compute="_compute_show_button_create_landed_costs",
        store=True,
    )
    narration_text = fields.Text(string='Terms and Conditions', tracking=True)
    is_landed_cost_validated = fields.Boolean(string="Landed Cost Validated",default=False)

    # def is_pass_custom(self):
    #     return super().is_pass_custom() + True if self.order_type_id else False


    @api.depends("invoice_line_ids.product_id")
    def _compute_show_button_create_landed_costs(self):
        for move in self:
            # Show the button only if any line has a product with landed_cost_ok
            move.show_button_create_landed_costs = any(
                line.product_id.landed_cost_ok
                for line in move.invoice_line_ids
                if line.product_id
            )

    @api.depends('line_ids', 'line_ids.is_landed_costs_line', 'line_ids.product_id', 'line_ids.product_id.type')
    def _compute_landed_costs_visible(self):
        for account_move in self:
            if account_move.landed_costs_ids:
                account_move.landed_costs_visible = False
            else:
                account_move.landed_costs_visible = any(
                    line.is_landed_costs_line or (line.product_id and line.product_id.type == 'service')
                    for line in account_move.line_ids
                )
