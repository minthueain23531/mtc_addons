from odoo import models, fields, api

class AccountReport(models.Model):
    _inherit = 'account.report'

    filter_order_type = fields.Boolean(
        string="Order Types",
        compute=lambda x: x._compute_report_option_filter('filter_order_type'), readonly=False, store=True,
        depends=['root_report_id', 'section_main_report_ids'],
    )
    multi_account_type_selection_ids = fields.Many2many(
        'ir.model.fields.selection',
        'account_report_multi_account_type_rel',
        'report_id',
        'selection_id',
        string="Multi Account Types",
        domain=[('field_id.model', '=', 'account.account'), ('field_id.name', '=', 'account_type')],
        help="If set, these account types are applied automatically in the report domain and take priority over the standard Account Types filter.",
    )

    def _init_options_partner(self, options, previous_options):
        res = super()._init_options_partner(options, previous_options)
        return res

    def _init_options_order_type(self, options, previous_options=None):
        if not self.filter_order_type:
            return

        options['order_type'] = True
        options['order_type_ids'] = (previous_options or {}).get('order_type_ids', [])
        options['available_order_types'] = self.env['order.type'].search_read([], ['id', 'name'])

    def _get_effective_multi_account_type_selection_ids(self):
        self.ensure_one()
        if self.multi_account_type_selection_ids:
            return self.multi_account_type_selection_ids
        if self.root_report_id and self.root_report_id.multi_account_type_selection_ids:
            return self.root_report_id.multi_account_type_selection_ids
        return self.env['ir.model.fields.selection']

    def _init_options_multi_account_type(self, options, previous_options=None):
        selection_records = self._get_effective_multi_account_type_selection_ids()
        if selection_records:
            options['multi_account_type_values'] = selection_records.mapped('value')

    def _get_options_account_type_domain(self, options):
        selected_multi_account_types = options.get('multi_account_type_values') or []
        if selected_multi_account_types:
            return [('account_id.account_type', 'in', selected_multi_account_types)]
        return super()._get_options_account_type_domain(options)

    def _get_options_domain(self, options, date_scope=None):
        domain = super()._get_options_domain(options, date_scope)
        if options.get('order_type_ids'):
            domain.append(('move_id.order_type_id', 'in', options['order_type_ids']))
        return domain

    # def _get_lines(self, options, line_id=None):
    #     # Call the original _get_lines method
    #     lines = super()._get_lines(options, line_id)
    #
    #     # Filter out lines where hide_line is True
    #     filtered_lines = []
    #     for line in lines:
    #         # Extract report_line_id from the columns list
    #         report_line_id = None
    #         if line.get('columns'):
    #             for column in line.get('columns'):
    #                 if column.get('report_line_id'):
    #                     report_line_id = column.get('report_line_id')
    #                     break  # Exit the loop once report_line_id is found
    #
    #         # If report_line_id is found, check the hide_line field
    #         if report_line_id:
    #             report_line = self.env['account.report.line'].browse(report_line_id)
    #             if not report_line.hide_line:
    #                 filtered_lines.append(line)
    #         else:
    #             # If no report_line_id is found, include the line by default
    #             filtered_lines.append(line)
    #
    #     return filtered_lines
