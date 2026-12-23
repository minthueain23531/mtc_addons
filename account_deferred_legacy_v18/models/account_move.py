# -*- coding: utf-8 -*-
from odoo import api, models, fields, _
from odoo.exceptions import UserError


class AccountMove(models.Model):
    _inherit = 'account.move'

    asset_expense_count = fields.Integer(compute='compute_asset_expense_count')
    asset_sale_count = fields.Integer(compute='compute_asset_sale_count')

    @api.depends('line_ids.asset_ids')
    def compute_asset_expense_count(self):
        for rec in self:
            asset_ids = rec.line_ids.asset_ids.filtered(lambda x: x.asset_type == "expense")
            rec.asset_expense_count = len(asset_ids)

    @api.depends('line_ids.asset_ids')
    def compute_asset_sale_count(self):
        for rec in self:
            asset_ids = rec.line_ids.asset_ids.filtered(lambda x: x.asset_type == "sale")
            rec.asset_sale_count = len(asset_ids)

    def action_open_expense_asset_ids(self):
        super().action_open_asset_ids()
        return self.asset_ids.filtered(lambda x: x.asset_type == "expense").open_asset(['list', 'form'])

    def action_open_sale_asset_ids(self):
        super().action_open_asset_ids()
        return self.asset_ids.filtered(lambda x: x.asset_type == "sale").open_asset(['list', 'form'])


    def _auto_create_asset(self):
        """
        v18 + classic deferral behavior:
        - If account is 'purchase', use built-in model_ids logic (super).
        - If account is 'sale' or 'expense', use single account.asset model (account.account.asset_model).
        """
        created = self.env['account.asset']

        for move in self:
            if not move.is_invoice():
                continue

            for line in move.line_ids:
                if not (
                    line.account_id
                    and line.account_id.get_can_asset_create()
                    # and line.account_id.create_asset != 'no'
                    and not (line.currency_id or move.currency_id).is_zero(line.price_total)
                    and not line.asset_ids
                    and not line.tax_line_id
                ):
                    continue

                asset_type = line.account_id.asset_type or 'purchase'
                if asset_type == 'purchase':
                    # Let core handle asset creation for purchases
                    continue

                model = line.account_id.asset_model
                if not model:
                    raise UserError(_(
                        "Account %s is configured for deferred recognition but has no model.",
                        line.account_id.display_name
                    ))

                units = max(1, int(line.quantity)) if getattr(line.account_id, 'multiple_assets_per_line', False) else 1

                base_vals = {
                    'name': line.name or line.account_id.display_name,
                    'company_id': line.company_id.id,
                    'currency_id': line.company_currency_id.id,
                    'analytic_distribution': line.analytic_distribution,
                    'original_move_line_ids': [(6, 0, line.ids)],
                    'state': 'draft',
                    'acquisition_date': move.invoice_date if not move.reversed_entry_id else move.reversed_entry_id.invoice_date,
                    'asset_type': asset_type,
                    'model_id': model.id,
                    'method': model.method,
                    'method_number': model.method_number,
                    'method_period': model.method_period,
                    'method_progress_factor': model.method_progress_factor,
                    'prorata_computation_type': model.prorata_computation_type,
                    'account_asset_id': model.account_asset_id.id,
                    'account_depreciation_id': model.account_depreciation_id.id,
                    'account_depreciation_expense_id': model.account_depreciation_expense_id.id,
                    'journal_id': model.journal_id.id,
                }
                for i in range(units):
                    vals = dict(base_vals)
                    if units > 1:
                        vals['name'] = _("%(line)s (%(i)s of %(n)s)", line=line.name, i=i + 1, n=units)
                    rec = self.env['account.asset'].with_context(default_asset_type=asset_type).create(vals)
                    created |= rec
                    if line.account_id.create_asset == 'validate':
                        rec.validate()
                    rec.message_post(body=_("Asset created from invoice: %s", move._get_html_link()))
                    if hasattr(rec, '_post_non_deductible_tax_value'):
                        rec._post_non_deductible_tax_value()

        # Now let the core engine do its normal asset (purchase) auto-creation
        created |= super()._auto_create_asset()
        return created
