from odoo import fields, models


class AccountMove(models.Model):
    _inherit = 'account.move'

    unrealized_revaluation_source_move_id = fields.Many2one(
        comodel_name='account.move',
        string='Source Unrealized Revaluation Entry',
        index=True,
        copy=False,
        readonly=True,
        check_company=True,
        ondelete='restrict',
    )
    unrealized_revaluation_custom_move_ids = fields.One2many(
        comodel_name='account.move',
        inverse_name='unrealized_revaluation_source_move_id',
        string='Custom Unrealized Revaluation Entries',
        readonly=True,
    )
    unrealized_revaluation_entry_type = fields.Selection(
        selection=[
            ('valuation_transfer', 'Valuation Transfer'),
            ('profit_loss_transfer', 'Profit/Loss Transfer'),
            ('custom_reversal', 'Custom Reversal'),
        ],
        string='Unrealized Revaluation Entry Type',
        index=True,
        copy=False,
        readonly=True,
    )
    is_unrealized_revaluation_source = fields.Boolean(
        string='Unrealized Revaluation Source Entry',
        index=True,
        copy=False,
        readonly=True,
    )

    _sql_constraints = [
        (
            'unrealized_revaluation_source_type_unique',
            'UNIQUE(unrealized_revaluation_source_move_id, unrealized_revaluation_entry_type)',
            'Only one custom entry of each type is allowed per unrealized revaluation entry.',
        ),
    ]

    def _get_state_synced_unrealized_moves(self):
        return self.mapped('unrealized_revaluation_custom_move_ids').filtered(
            lambda move: move.unrealized_revaluation_entry_type in (
                'valuation_transfer',
                'profit_loss_transfer',
            )
        )

    def action_post(self):
        result = super().action_post()
        if not self.env.context.get('skip_unrealized_revaluation_state_sync'):
            custom_moves = self.filtered(
                'is_unrealized_revaluation_source'
            )._get_state_synced_unrealized_moves().filtered(
                lambda move: move.state == 'draft'
            )
            if custom_moves:
                custom_moves.with_context(skip_unrealized_revaluation_state_sync=True).action_post()
        return result

    def button_draft(self):
        result = super().button_draft()
        if not self.env.context.get('skip_unrealized_revaluation_state_sync'):
            custom_moves = self.filtered(
                'is_unrealized_revaluation_source'
            )._get_state_synced_unrealized_moves().filtered(
                lambda move: move.state in ('posted', 'cancel')
            )
            if custom_moves:
                custom_moves.with_context(
                    skip_unrealized_revaluation_state_sync=True
                ).button_draft()
        return result

    def button_cancel(self):
        result = super().button_cancel()
        if not self.env.context.get('skip_unrealized_revaluation_state_sync'):
            custom_moves = self.filtered(
                'is_unrealized_revaluation_source'
            )._get_state_synced_unrealized_moves().filtered(
                lambda move: move.state != 'cancel'
            )
            if custom_moves:
                custom_moves.with_context(
                    skip_unrealized_revaluation_state_sync=True
                ).button_cancel()
        return result
