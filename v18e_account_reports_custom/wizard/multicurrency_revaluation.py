from odoo import Command, models


class MulticurrencyRevaluationWizard(models.TransientModel):
    _inherit = 'account.multicurrency.revaluation.wizard'

    def _get_move_vals(self):
        move_vals = super()._get_move_vals()
        options = self.env.context.get('multicurrency_revaluation_report_options', {})
        currency_rates = options.get('currency_rates', {})
        line_commands = list(move_vals.get('line_ids', []))

        # Standard revaluation lines are generated in pairs. The first line of
        # each pair contains the rate-bearing provision label shown in preview
        # and on the resulting journal entry.
        for line_index in range(0, len(line_commands), 2):
            line_command = line_commands[line_index]
            if line_command[0] != Command.CREATE:
                continue
            line_values = dict(line_command[2])
            rate_data = currency_rates.get(str(line_values.get('currency_id')))
            if not rate_data:
                continue

            source_label = self.env[
                'account.multicurrency.revaluation.report.handler'
            ]._get_rate_source_label(rate_data)
            line_values['name'] = '%s — %s' % (line_values['name'], source_label)
            line_commands[line_index] = Command.create(line_values)

        move_vals['line_ids'] = line_commands
        return move_vals
