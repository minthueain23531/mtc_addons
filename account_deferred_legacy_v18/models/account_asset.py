# -*- coding: utf-8 -*-
from odoo import api, fields, models

class AccountAsset(models.Model):
    _inherit = 'account.asset'

    # Persisted type, so it never flips back after create.
    asset_type = fields.Selection([
        ('sale', 'Deferred Revenue'),
        ('expense', 'Deferred Expense'),
        ('purchase', 'Asset'),
    ], required=True, default=lambda self: self.env.context.get('default_asset_type', 'purchase'),
       index=True, copy=True)

    @api.model_create_multi
    def create(self, vals_list):
        """
        Override create to default 'asset_type' based on context or
        original move line accounts, supporting multi-record creation.
        """
        for vals in vals_list:
            if not vals.get('asset_type'):
                # Try context first
                t = self.env.context.get('default_asset_type')
                if not t:
                    aml_ids = []
                    for cmd in vals.get('original_move_line_ids', []):
                        if cmd[0] == 6 and len(cmd) > 1:
                            aml_ids += cmd[2]
                        elif cmd[0] == 4 and len(cmd) > 1:
                            aml_ids.append(cmd[1])
                    if aml_ids:
                        line = self.env['account.move.line'].browse(aml_ids[0])
                        t = line.account_id.asset_type or 'purchase'
                vals['asset_type'] = t or 'purchase'
        return super(AccountAsset, self).create(vals_list)
