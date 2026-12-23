from collections import defaultdict

from odoo import _, fields, models
from odoo.exceptions import ValidationError


class StockMove(models.Model):
    _inherit = 'stock.move'

    back_date = fields.Datetime(
        string='Effective Date',
        copy=False,
        index=True,
    )

    def _prepare_account_move_vals(
        self, credit_account_id, debit_account_id, journal_id, qty,
        description, svl_id, cost,
    ):
        vals = super()._prepare_account_move_vals(
            credit_account_id, debit_account_id, journal_id, qty,
            description, svl_id, cost,
        )
        if self.back_date:
            vals['date'] = self._get_back_date_in_company_timezone().date()
        return vals

    def _get_back_date_in_company_timezone(self):
        self.ensure_one()
        company_tz = self.company_id.resource_calendar_id.tz or self.env.user.tz
        return fields.Datetime.context_timestamp(
            self.with_context(tz=company_tz), self.back_date,
        )

    def _validate_back_dates(self):
        now = fields.Datetime.now()
        lock_violations_by_key = {}
        for move in self.filtered('back_date'):
            effective_date = move.back_date
            if effective_date > now:
                raise ValidationError(_('The effective date cannot be in the future.'))
            if effective_date == now:
                continue

            company = move.company_id
            if not company.expired_stock_back_date:
                raise ValidationError(_(
                    'Backdating is not authorized for %(company)s. Set an authorization expiry '
                    'in Inventory settings first.',
                    company=company.display_name,
                ))
            if now > company.expired_stock_back_date:
                raise ValidationError(_(
                    'The backdate authorization for %(company)s expired on %(expiry)s.',
                    company=company.display_name,
                    expiry=company.expired_stock_back_date,
                ))

            effective_local = move._get_back_date_in_company_timezone()
            current_local = fields.Datetime.context_timestamp(
                move.with_context(tz=company.resource_calendar_id.tz or self.env.user.tz),
                now,
            )
            if company.stock_back_date_method == 'month' and (
                effective_local.year,
                effective_local.month,
            ) != (current_local.year, current_local.month):
                raise ValidationError(_(
                    'The effective date must be in the current month and year.',
                ))
            if company.stock_back_date_method == 'year' and effective_local.year != current_local.year:
                raise ValidationError(_('The effective date must be in the current year.'))

            accounting_date = effective_local.date()
            lock_key = (company.id, accounting_date)
            if lock_key not in lock_violations_by_key:
                lock_violations_by_key[lock_key] = company._get_lock_date_violations(
                    accounting_date,
                    sale=False,
                    purchase=False,
                    tax=False,
                )
            lock_violations = lock_violations_by_key[lock_key]
            if lock_violations:
                raise ValidationError(_(
                    'The effective date %(date)s is in a locked accounting period.',
                    date=accounting_date,
                ))

    def _apply_back_date_to_stock_records(self):
        moves_by_date = defaultdict(list)
        for move in self.filtered('back_date'):
            moves_by_date[move.back_date].append(move.id)
        for back_date, move_ids in moves_by_date.items():
            moves = self.browse(move_ids)
            moves.write({'date': back_date})
            moves.move_line_ids.write({'date': back_date})

    def _set_valuation_layer_back_dates(self, valuation_layers):
        layers_by_date = defaultdict(list)
        for valuation_layer in valuation_layers.filtered(
            lambda layer: layer.stock_move_id.back_date
        ):
            layers_by_date[valuation_layer.stock_move_id.back_date].append(
                valuation_layer.id
            )
        for back_date, layer_ids in layers_by_date.items():
            self.env.cr.execute(
                'UPDATE stock_valuation_layer SET create_date = %s WHERE id IN %s',
                (back_date, tuple(layer_ids)),
            )
        if layers_by_date:
            valuation_layers.invalidate_recordset(['create_date'])

    def _create_in_svl(self, forced_quantity=None):
        self._validate_back_dates()
        self._apply_back_date_to_stock_records()
        valuation_layers = super()._create_in_svl(forced_quantity=forced_quantity)
        self._set_valuation_layer_back_dates(valuation_layers)
        return valuation_layers

    def _create_out_svl(self, forced_quantity=None):
        self._validate_back_dates()
        self._apply_back_date_to_stock_records()
        valuation_layers = super()._create_out_svl(forced_quantity=forced_quantity)
        self._set_valuation_layer_back_dates(valuation_layers)
        return valuation_layers
