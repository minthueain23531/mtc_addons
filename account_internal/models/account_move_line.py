from odoo import models,fields,api


class AccountMoveLine(models.Model):
    _inherit = 'account.move.line'

    product_code = fields.Char(
        string="Product Code",
        related='product_id.default_code',
        store=True
    )
    remark = fields.Char(string='Remark')
    # for report_py3o
    def _get_tax_ids(self):
        tax = [x.name for x in self.tax_ids]
        return ", ".join(tax) if tax else ""

    def discount_amount(self):
        self.ensure_one()
        if self.discount_amt:
            return self.discount_amt
        if self.discount:
            return (self.quantity * self.price_unit) * self.discount / 100
        return 0.0

    def _reconcile_plan_with_sync(self, plan_list, all_amls):

        payment_date = False

        payment_lines = all_amls.filtered(
            lambda l: l.payment_id
        )

        if payment_lines:
            payment_date = payment_lines[0].date

        return super(
            AccountMoveLine,
            self.with_context(
                exchange_payment_date=payment_date
            )
        )._reconcile_plan_with_sync(plan_list, all_amls)

    def _prepare_exchange_difference_move_vals(
            self, amounts_list, company=None, exchange_date=None, **kwargs):

        res = super()._prepare_exchange_difference_move_vals(
            amounts_list,
            company=company,
            exchange_date=exchange_date,
            **kwargs
        )

        payment_date = self.env.context.get('exchange_payment_date')

        if payment_date:
            res['move_values']['date'] = payment_date

        return res

    def _create_exchange_difference_moves(self, exchange_diff_values_list):
        exchange_moves = super()._create_exchange_difference_moves(exchange_diff_values_list)
        exchange_moves._store_exchange_reconciliation_sources()
        return exchange_moves

    hide_sale_qty_uom = fields.Boolean(
        compute='_compute_hide_sale_qty_uom'
    )

    @api.depends(
        'product_id',
        'product_id.categ_id',
        'product_id.uom_id'
    )
    def _compute_hide_sale_qty_uom(self):
        for line in self:
            line.hide_sale_qty_uom = (
                    line.product_id.categ_id.default_uom_category_id
                    and line.product_id.categ_id.default_uom_category_id.name == 'TON only'
                    and line.product_id.uom_id
                    and line.product_id.uom_id.name == 'TON'
            )