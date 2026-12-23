from odoo import models,fields,api


class AccountPayment(models.Model):
    _inherit = 'account.payment'

    analytic_distribution = fields.Json(
        'Analytic Distribution',
    )
    analytic_precision = fields.Integer(default=2)
    voucher_code = fields.Char('Voucher Code', related="move_id.voucher_code", store=True)

    # @api.depends('move_id.voucher_code', 'state')
    # def _compute_voucher_code(self):
    #     for payment in self:
    #         if payment.id and not payment.name and payment.state in ('in_process', 'paid'):
    #             payment.name = payment.move_id.voucher_code


    def action_post(self):
        """Override to set res_branch_id on the created move"""
        res = super().action_post()

        for payment in self:
            if payment.move_id and payment.res_branch_id:
                payment.move_id.write({
                    'res_branch_id': payment.res_branch_id.id
                })

        return res

    def write(self, vals):
        res = super().write(vals)
        if 'analytic_distribution' in vals and self.move_id:
            move_lines = self.env['account.move.line'].search([('move_id', '=', self.move_id.id)])
            if not move_lines:
                return res
            move_lines.write({'analytic_distribution': vals['analytic_distribution']})
        return res

    def _prepare_move_line_default_vals(self, write_off_line_vals=None, force_balance=None):
        res = super()._prepare_move_line_default_vals(write_off_line_vals, force_balance)
        for rec in res:
            if self.analytic_distribution:
                rec['analytic_distribution'] = self.analytic_distribution
            # if self.res_branch_id:
            #     rec['branch_id'] = self.res_branch_id.id
        return res

    @api.onchange('res_branch_id')
    def onchange_res_branch_id(self):
        self.analytic_distribution = self.res_branch_id.analytic_distribution
