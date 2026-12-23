from odoo import models, fields, api, _


class SaleTarget(models.Model):
    _name = 'sales.target'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _description = 'Sales Target'

    name = fields.Char(string="Sale Target", readonly=True, copy=False, index=True)
    from_date = fields.Date('From Date', required=True, tracking=True)
    to_date = fields.Date('To Date', required=True, tracking=True)
    salesperson_id = fields.Many2one('hr.employee', string='Salesperson', copy=False, tracking=True)
    sale_team_id = fields.Many2one('crm.team', string='Sales Team', tracking=True)

    amount_target_product_line = fields.One2many(
        'sales.amount.target.product.line', 'target_id',
        string='Amount Target Lines', copy=True
    )

    state = fields.Selection([
        ('draft', 'Draft'),
        ('confirm', 'Confirmed'),
        ('cancel', 'Cancelled')
    ], string="Status", default='draft', tracking=True)
    target_id = fields.Many2one('sale.target.generate', string='Target Name', readonly=True, copy=False)

    def action_confirm(self):
        self.write({'state': 'confirm'})

    def action_cancel(self):
        self.write({'state': 'cancel'})

    def action_draft(self):
        self.write({'state': 'draft'})

    def action_calculate_lines(self):
        for rec in self:
            rec.amount_target_product_line.action_calculate_actual()


class SalesAmountTargetLine(models.Model):
    _name = "sales.amount.target.product.line"
    _description = 'Sales Amount Target Product Lines'

    category_id = fields.Many2one(
        'product.category', string='Product Category', required=True
    )
    quantity = fields.Float('Target Quantity', required=True, digits=(16, 2))
    actual_quantity = fields.Float('Actual Quantity', digits=(16, 2), store=True)

    amount = fields.Float('Target Amount (MMK)', required=True, digits=(16, 2))
    actual_amount = fields.Float('Actual Amount (MMK)', digits=(16, 2), store=True)

    target_id = fields.Many2one('sales.target', string='Sales Target', required=True,
                                ondelete='cascade', index=True)

    def action_calculate_actual(self):
        """Manually calculate actual sales quantity & amount for each category in MMK."""
        company_currency = self.env.company.currency_id  # MMK

        for line in self:
            if not line.category_id or not line.target_id:
                line.actual_amount = 0.0
                line.actual_quantity = 0.0
                continue

            domain = [
                ('state', '=', 'sale'),
                ('date_order', '>=', line.target_id.from_date),
                ('date_order', '<=', line.target_id.to_date),
                ('order_line.product_id.categ_id', '=', line.category_id.id),
            ]
            if line.target_id.salesperson_id:
                domain.append(('employee_id', '=', line.target_id.salesperson_id.id))
            if line.target_id.sale_team_id:
                domain.append(('team_id', '=', line.target_id.sale_team_id.id))

            sale_orders = self.env['sale.order'].search(domain)

            actual_qty = 0.0
            actual_amt = 0.0

            for order in sale_orders:
                order_currency = order.currency_id
                for so_line in order.order_line.filtered(lambda l: l.product_id.categ_id == line.category_id):
                    # Convert subtotal to company currency
                    subtotal_in_mmk = order_currency._convert(
                        so_line.price_subtotal,
                        company_currency,
                        order.company_id,
                        order.date_order or fields.Date.today(),
                    )
                    actual_qty += so_line.product_uom_qty
                    actual_amt += subtotal_in_mmk

            line.actual_quantity = actual_qty
            line.actual_amount = actual_amt
