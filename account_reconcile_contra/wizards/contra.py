from odoo import api, fields, models, _
from odoo.exceptions import ValidationError


class CheckContra(models.Model):
    _name = 'contra.check'
    _description = "Contra Check"

    name = fields.Char('Name')
    move_id = fields.Many2one('account.move', string="Move Entry")
    move_ids = fields.Many2many('account.move', 'rel_contra_moves', 'contra_id', 'move_id', string="Contras", domain="[('id', 'in', filter_move_ids)]")
    filter_move_ids = fields.Many2many('account.move', 'rel_contra_move_filter', 'contra_id', 'move_id', string="Moves Filter")
    date = fields.Date('Date', default=fields.Datetime.now)

    @api.onchange('move_id')
    def onchange_move_id(self):
        res = self.check_contra()
        self.filter_move_ids = [(6, 0, res)]

    def check_contra(self):
        move_id = self.move_id
        sp_id = None
        res_move_ids = []
        line_ids = self.env['payment.request.line']
        if not move_id:
            return []
        move_type = move_id.move_type
        if move_type in ['in_invoice', 'out_refund']:
            if move_type in ['in_invoice']:
                purchase_id = move_id.line_ids.purchase_line_id.order_id
                if purchase_id:
                    sp_id = purchase_id[0]
            if move_type in ['out_refund']:
                sale_id = move_id.line_ids.sale_line_ids.order_id
                if sale_id:
                    sp_id = sale_id[0]
            if move_id or sp_id:
                if move_type in ['in_invoice']:
                    if not sp_id:
                        sp_id = self.env['purchase.order']
                    line_ids += self.env['payment.request.line'].search([('currency_id', '=', move_id.currency_id.id), ('request_id.partner_id', '=', move_id.partner_id.id), ('move_ids', '=', False),('purchase_ids', '=', False)])
                    if move_id:
                        line_ids += self.env['payment.request.line'].search(
                            [('currency_id', '=', move_id.currency_id.id), ('request_id.partner_id', '=', move_id.partner_id.id), ('move_ids', 'in', move_id.id)])
                    if sp_id:
                        line_ids += self.env['payment.request.line'].search(
                            [('currency_id', '=', move_id.currency_id.id), ('request_id.partner_id', '=', move_id.partner_id.id), ('purchase_ids', 'in', sp_id.id)])
                    # line_ids = self.env['payment.request.line'].search([('request_id.partner_id', '=', move_id.partner_id.id), '|', ('move_ids', 'in', move_id.id), ('purchase_ids', '=', sp_id.id)])

                elif move_type in ['out_refund']:
                    if not sp_id:
                        sp_id = self.env['sale.order']
                    line_ids += self.env['payment.request.line'].search([('currency_id', '=', move_id.currency_id.id), ('request_id.partner_id', '=', move_id.partner_id.id),('invoice_ids', '=', False),('sale_ids', '=', False)])
                    if move_id:
                        line_ids += self.env['payment.request.line'].search([('currency_id', '=', move_id.currency_id.id), ('request_id.partner_id', '=', move_id.partner_id.id), ('invoice_ids', 'in', move_id.id)])
                    if sp_id:
                        line_ids += self.env['payment.request.line'].search([('currency_id', '=', move_id.currency_id.id),('request_id.partner_id', '=', move_id.partner_id.id), ('sale_ids', 'in', sp_id.id)])
                    # line_ids = self.env['payment.request.line'].search([('request_id.partner_id', '=', move_id.partner_id.id), '|', ('invoice_ids', 'in', move_id.id), ('sale_ids', '=', sp_id.id)])

            if line_ids:
                for i in line_ids:
                    if i.payment_ids:
                        result_payment_id = i.payment_ids.filtered(lambda x: x.contra_move_id.state in ['draft'])
                        if result_payment_id:
                            res_move_ids += result_payment_id.contra_move_id.ids
                    # if i.payment_id.contra_move_id.state in ['draft']:
                    #     res_move_ids.append(i.payment_id.contra_move_id.id)
        else:
            show_list = move_id.get_to_post_contra()
            if show_list:
                res_move_ids += show_list.ids
        if res_move_ids:
            contra_moves = self.env['account.move'].browse(res_move_ids)

            # refresh compute for update balance
            contra_moves._compute_entry_balance()

            # final check contra move has remaining balance
            res_move_ids = contra_moves.filtered(lambda x: x.entry_balance != 0.0).ids
        return res_move_ids

    def action_post(self):
        if not self.move_ids:
            raise ValidationError('Not Selected Contra Entry')
        for move in self.move_ids:
            if self.date:
                move.date = self.date
                for l in move.line_ids:
                    l.date = self.date
                    l.date_maturity = self.date
            if move.state == 'draft' and move.amount_total != move.entry_balance and len(move.line_ids) == 2:
                move = move.with_context(check_move_validity=False)

                amount = move.entry_balance * -1
                amount_currency = move.entry_balance_currency * -1
                for line in move.line_ids:
                    if line.debit > 0:
                        line.write({
                            'debit': amount,
                            'credit': 0.0,
                            'amount_currency': amount_currency,
                        })
                    elif line.credit > 0:
                        line.write({
                            'debit': 0.0,
                            'credit': amount,
                            'amount_currency': -amount_currency,
                        })
                check_move = move.with_context(check_move_validity=True)
                with check_move._check_balanced({'records': check_move}):
                    pass

            move.action_post()
