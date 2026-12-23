from odoo import models, fields, api, _
import copy
from odoo.exceptions import ValidationError, UserError


class PurchaseAgreementLine(models.Model):
    _inherit = "purchase.requisition.line"

    subtotal = fields.Float(compute='_compute_subtotal', string='Subtotal')
    amount_landed_cost = fields.Float('Landed Cost')
    amount_subtotal_with_landed_cost = fields.Float('Subtotal With Landed Cost',
                                                    compute='_compute_subtotal_with_landed_cost')
    remark = fields.Char(string="Remark")
    # sec_uom = fields.Float(
    #     string="Secondary UOM",
    #     compute="_compute_sec_uom",
    #     inverse="_inverse_sec_uom",
    #     store=True,
    # )
    #
    # @api.depends('product_qty', 'product_uom_id', 'product_id')
    # def _compute_sec_uom(self):
    #     for rec in self:
    #         if (
    #                 rec.product_id
    #                 and rec.product_uom_id
    #                 and rec.product_id.allow_uom_ids
    #                 and len(rec.product_id.allow_uom_ids) == 2
    #         ):
    #             sec_uom_uom_id = rec.product_id.allow_uom_ids - rec.product_uom_id
    #             if sec_uom_uom_id and len(sec_uom_uom_id) == 1:
    #                 rec.sec_uom = rec.product_uom_id._compute_quantity(
    #                     rec.product_qty, sec_uom_uom_id[0], rounding_method='HALF-UP'
    #                 )
    #             else:
    #                 rec.sec_uom = rec.product_qty
    #         else:
    #             rec.sec_uom = rec.product_qty
    #
    # def _inverse_sec_uom(self):
    #     for rec in self:
    #         if (
    #                 rec.product_id
    #                 and rec.product_uom_id
    #                 and rec.product_id.allow_uom_ids
    #                 and len(rec.product_id.allow_uom_ids) == 2
    #         ):
    #             sec_uom_uom_id = rec.product_id.allow_uom_ids - rec.product_uom_id
    #             if sec_uom_uom_id and len(sec_uom_uom_id) == 1:
    #                 rec.product_qty = sec_uom_uom_id[0]._compute_quantity(
    #                     rec.sec_uom, rec.product_uom_id, rounding_method='HALF-UP'
    #                 )

    sec_uom = fields.Float(string='Secondary UOM')

    # def qty_unit_convertor(self, field):
    #     if self.product_id and self.product_uom_id and self.product_id.allow_uom_ids and len(
    #             self.product_id.allow_uom_ids) == 2:
    #         if self.product_uom_id:
    #             sec_uom_uom_id = self.product_id.allow_uom_ids - self.product_uom_id
    #             if sec_uom_uom_id and len(sec_uom_uom_id) == 1:
    #                 if field == 'sec_uom':
    #                     self.product_qty = sec_uom_uom_id._compute_quantity(self.sec_uom, self.product_uom_id,
    #                                                                         rounding_method='HALF-UP')
    #                 elif field == 'product_qty':
    #                     self.sec_uom = self.product_uom_id._compute_quantity(self.product_qty, sec_uom_uom_id,
    #                                                                       rounding_method='HALF-UP')
    #
    # @api.onchange('product_qty')
    # def qty_unit_convertor_product_qty(self):
    #     for rec in self:
    #         rec.qty_unit_convertor('product_qty')
    #
    # @api.onchange('sec_uom')
    # def qty_unit_convertor_sec_uom(self):
    #     for rec in self:
    #         rec.qty_unit_convertor('sec_uom')

    @api.depends('price_unit', 'product_qty')
    def _compute_subtotal(self):
        for rec in self:
            rec.subtotal = rec.price_unit * rec.product_qty

    @api.depends('subtotal', 'amount_landed_cost')
    def _compute_subtotal_with_landed_cost(self):
        for rec in self:
            rec.amount_subtotal_with_landed_cost = rec.subtotal + rec.amount_landed_cost
    # @api.depends('subtotal', 'amount_landed_cost')
    # def _compute_subtotal_with_landed_cost(self):
    #     for rec in self:
    #         converted_landed_cost = self.env.company.currency_id._convert(
    #             rec.amount_landed_cost,
    #             rec.requisition_id.currency_id,
    #             self.env.company,
    #             rec.requisition_id.shipment_date or fields.Date.context_today(rec)
    #         )
    #         rec.amount_subtotal_with_landed_cost = rec.subtotal + converted_landed_cost


class PurchaseAgreement(models.Model):
    _inherit = "purchase.requisition"

    landed_cost_line = fields.One2many('po.landed.cost', 'pa_id', string="Landed Cost Line", copy=True)

    @api.depends('landed_cost_line.price_unit',
                 'line_ids.amount_subtotal_with_landed_cost', 'line_ids.price_unit', 'line_ids.product_qty',
                 'total_tax')
    def _compute_total_landed_cost(self):
        for rec in self:
            # Sum of landed costs
            rec.subtotal_with_landed_cost = sum(rec.line_ids.mapped('amount_subtotal_with_landed_cost'))
            rec.total_landed_cost = sum(rec.line_ids.mapped('amount_landed_cost'))
            # rec.total_landed_cost = sum(
            #     self.env.company.currency_id._convert(
            #         line.amount_landed_cost,
            #         rec.currency_id,
            #         self.env.company,
            #         rec.shipment_date or fields.Date.context_today(rec)
            #     ) for line in rec.line_ids
            # )

            rec.subtotal_total_unit_price = sum(line.price_unit * line.product_qty for line in rec.line_ids)

            if rec.line_ids and any(rec.line_ids.mapped('amount_subtotal_with_landed_cost')):
                # Use subtotal with landed cost if available
                if all(tax.price_include_override == 'tax_excluded' for tax in rec.line_ids.mapped('tax_ids')):
                    rec.amount_total = sum(rec.line_ids.mapped('amount_subtotal_with_landed_cost')) + rec.total_tax
                else:
                    rec.amount_total = sum(rec.line_ids.mapped('amount_subtotal_with_landed_cost'))
            else:
                # Fallback: compute from unit price * qty
                if all(tax.price_include_override == 'tax_excluded' for tax in rec.line_ids.mapped('tax_ids')):
                    rec.amount_total = sum(line.price_unit * line.product_qty for line in rec.line_ids) + rec.total_tax
                else:
                    rec.amount_total = sum(line.price_unit * line.product_qty for line in rec.line_ids)

    # @api.depends(
    #     'landed_cost_line.price_unit',
    #     'line_ids.amount_subtotal_with_landed_cost',
    #     'line_ids.price_unit',
    #     'line_ids.product_qty',
    #     'total_tax'
    # )
    # def _compute_total_landed_cost(self):
    #     for rec in self:
    #         # Convert each line's landed cost to record currency
    #         total_landed_cost = 0.0
    #         subtotal_with_landed_cost_lines = []
    #
    #         for line in rec.line_ids:
    #             # Convert amount_landed_cost to record currency
    #             converted_landed_cost = self.env.company.currency_id._convert(
    #                 line.amount_landed_cost,
    #                 rec.currency_id,
    #                 self.env.company,
    #                 rec.shipment_date or fields.Date.context_today(rec)
    #             )
    #             total_landed_cost += converted_landed_cost
    #
    #             # Convert subtotal with landed cost: price_unit*qty + landed cost
    #             converted_subtotal = (line.price_unit * line.product_qty) + converted_landed_cost
    #             print('converted subtotal ---------------', converted_subtotal)
    #             print('converted_landed_cost -------------', converted_landed_cost)
    #             subtotal_with_landed_cost_lines.append(converted_subtotal)
    #
    #         # Assign totals
    #         rec.total_landed_cost = total_landed_cost
    #         rec.subtotal_with_landed_cost = sum(subtotal_with_landed_cost_lines)
    #         rec.subtotal_total_unit_price = sum(line.price_unit * line.product_qty for line in rec.line_ids)
    #
    #         # Compute amount_total using converted subtotal with landed cost
    #         if rec.line_ids and subtotal_with_landed_cost_lines:
    #             if all(tax.price_include_override == 'tax_excluded' for tax in rec.line_ids.mapped('tax_ids')):
    #                 rec.amount_total = sum(subtotal_with_landed_cost_lines) + rec.total_tax
    #             else:
    #                 rec.amount_total = sum(subtotal_with_landed_cost_lines)
    #         else:
    #             # Fallback: compute from unit price * qty
    #             if all(tax.price_include_override == 'tax_excluded' for tax in rec.line_ids.mapped('tax_ids')):
    #                 rec.amount_total = sum(line.price_unit * line.product_qty for line in rec.line_ids) + rec.total_tax
    #             else:
    #                 rec.amount_total = sum(line.price_unit * line.product_qty for line in rec.line_ids)

    total_landed_cost = fields.Monetary(
        string='Total Landed Cost',
        compute='_compute_total_landed_cost',
        currency_field='currency_id',
        store=True
    )
    subtotal_with_landed_cost = fields.Monetary(
        string='Subtotal With Landed Cost',
        compute='_compute_total_landed_cost',
        currency_field='currency_id',
        store=True
    )
    subtotal_total_unit_price = fields.Monetary(
        string='Subtotal',
        compute='_compute_total_landed_cost',
        currency_field='currency_id',
        store=True
    )
    amount_total = fields.Monetary(
        string='Total',
        compute='_compute_total_landed_cost',
        currency_field='currency_id',
        store=True
    )

    def get_current_lines(self):
        self.ensure_one()
        lines = []

        for line in self.line_ids:
            if line.product_id.cost_method not in ('fifo', 'average') or not line.product_qty:
                continue
            qty = line.product_uom_id._compute_quantity(line.product_qty, line.product_id.uom_id, rounding_method='HALF-UP')
            vals = {
                'product_id': line.product_id.id,
                'quantity': qty,
                'weight': line.product_id.weight * qty,
                'volume': line.product_id.volume * qty,
                'line_id': line,
            }
            lines.append(vals)
        return lines

    def compute_landed_cost(self):
        total_qty = 0.0
        total_cost = 0.0
        total_weight = 0.0
        total_volume = 0.0
        total_line = 0.0
        all_val_line_values = self.get_current_lines()
        for val_line_values in all_val_line_values:
            total_qty += val_line_values.get('quantity', 0.0)
            total_weight += val_line_values.get('weight', 0.0)
            total_volume += val_line_values.get('volume', 0.0)
            total_line += 1
        po_landed_line = self.landed_cost_line

        # reset landed cost
        for reset in self.line_ids:
            reset.amount_landed_cost = 0.0
            reset.amount_subtotal_with_landed_cost = 0.0
        value = per_unit = 0.0
        if po_landed_line:
            for line in po_landed_line:
                for val in all_val_line_values:
                    if not line.pa_line_id:
                        if line.split_method == 'by_quantity' and total_qty:
                            per_unit = (line.price_unit / total_qty)
                            value = val['quantity'] * per_unit
                        elif line.split_method == 'by_weight' and total_weight:
                            per_unit = (line.price_unit / total_weight)
                            value = val['weight'] * per_unit
                        elif line.split_method == 'by_volume' and total_volume:
                            per_unit = (line.price_unit / total_volume)
                            value = val['volume'] * per_unit
                        elif line.split_method == 'equal':
                            value = (line.price_unit / total_line)
                        val['line_id'].amount_landed_cost += value
                        # line = val['line_id']

                        converted_landed_cost = self.env.company.currency_id._convert(
                            val['line_id'].amount_landed_cost,
                            val['line_id'].requisition_id.currency_id,
                            self.env.company,
                            val['line_id'].requisition_id.quotation_date or fields.Date.context_today(val['line_id'])
                        )
                        val['line_id'].amount_landed_cost = converted_landed_cost
                        val['line_id'].amount_subtotal_with_landed_cost = (
                                                                        val['line_id'].price_unit * val['line_id'].product_qty) + converted_landed_cost

                    else:
                        # if val['line_id'] == line.pa_line_id:
                        #     line.pa_line_id.amount_landed_cost += line.price_unit
                        #     line.pa_line_id.amount_subtotal_with_landed_cost = (
                        #                                                                line.pa_line_id.price_unit * line.pa_line_id.product_qty) + line.pa_line_id.amount_landed_cost
                        if val['line_id'] == line.pa_line_id:
                            pa_line = line.pa_line_id
                            # Convert price_unit (landed cost) from company currency → line currency
                            converted_landed_cost = self.env.company.currency_id._convert(
                                line.price_unit,
                                pa_line.requisition_id.currency_id,
                                self.env.company,
                                line.pa_id.quotation_date or fields.Date.context_today(line)
                            )

                            # Add converted landed cost to the line
                            pa_line.amount_landed_cost += converted_landed_cost
                            # Recalculate subtotal including converted landed cost
                            pa_line.amount_subtotal_with_landed_cost = (
                                                                               pa_line.price_unit * pa_line.product_qty
                                                                       ) + pa_line.amount_landed_cost

        else:
            for val in all_val_line_values:
                val['line_id'].amount_landed_cost = 0.0
                # val['line_id'].amount_subtotal_with_landed_cost = (val['line_id'].price_unit * val[
                #     'line_id'].product_qty) + val['line_id'].amount_landed_cost
                line = val['line_id']

                # Convert landed cost from company currency → line currency
                converted_landed_cost = self.env.company.currency_id._convert(
                    line.amount_landed_cost,
                    line.requisition_id.currency_id,
                    self.env.company,
                    line.requisition_id.quotation_date or fields.Date.context_today(line)
                )
                line.amount_landed_cost = converted_landed_cost
                # Compute subtotal including converted landed cost
                line.amount_subtotal_with_landed_cost = (line.price_unit * line.product_qty) + converted_landed_cost

class LandedCost(models.Model):
    _inherit = "po.landed.cost"

    pa_id = fields.Many2one('purchase.requisition', string="PA ID")
    pa_line_id = fields.Many2one('purchase.requisition.line', string="Specific Line",
                                 domain="[('requisition_id', '=', pa_id)]")

    @api.model_create_multi
    def create(self, vals_list):
        """
        Multi-record safe create method that triggers compute_landed_cost
        on related pa_id after creation.
        """
        records = super(LandedCost, self).create(vals_list)
        for rec in records:
            if rec.pa_id:
                rec.pa_id.compute_landed_cost()
        return records

    def write(self, vals):
        res = super().write(vals)
        for rec in self:
            if rec.pa_id:
                rec.pa_id.compute_landed_cost()
        return res

    def unlink(self):
        pa_ids = self.mapped('pa_id')
        res = super().unlink()
        for pa in pa_ids:
            pa.compute_landed_cost()
        return res
