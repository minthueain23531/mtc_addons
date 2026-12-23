from odoo import models, fields, api, _


class AccountPaymentRegister(models.TransientModel):
    _inherit = "account.payment.register"

    analytic_distribution = fields.Json(
        'Analytic Distribution',
    )
    analytic_precision = fields.Integer(default=2)

    def _create_payment_vals_from_wizard(self, batch_result=None):
        res = super()._create_payment_vals_from_wizard(batch_result=batch_result)
        res.update({
            'analytic_distribution': self.analytic_distribution,
        })
        return res

    @api.model
    def default_get(self, fields_list):
        res = super().default_get(fields_list)

        moves = self.env['account.move']
        if self._context.get('active_model') == 'account.move':
            moves = self.env['account.move'].browse(self._context.get('active_ids', []))
        elif self._context.get('active_model') == 'account.move.line':
            moves = self.env['account.move.line'].browse(
                self._context.get('active_ids', [])
            ).move_id

        analytic_distributions = {}

        for move in moves:
            for line in move.invoice_line_ids:
                if not line.analytic_distribution:
                    continue

                for analytic_id, percent in line.analytic_distribution.items():
                    analytic_distributions[analytic_id] = (
                        analytic_distributions.get(analytic_id, 0.0) + percent
                    )

        if analytic_distributions:
            res['analytic_distribution'] = analytic_distributions

        return res

