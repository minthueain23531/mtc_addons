from datetime import datetime, timedelta
from dateutil.relativedelta import relativedelta
import logging
import pytz

from odoo import api, fields, models, _
from odoo.exceptions import UserError


class IrSequence(models.Model):
    _inherit = 'ir.sequence'

    def _get_prefix_suffix(self, date=None, date_range=None):
        def _interpolate(s, d):
            return (s % d) if s else ''

        def _interpolation_dict():
            now = range_date = effective_date = datetime.now(pytz.timezone(self._context.get('tz') or 'UTC'))
            if date or self._context.get('ir_sequence_date'):
                effective_date = fields.Datetime.from_string(date or self._context.get('ir_sequence_date'))
            if date_range or self._context.get('ir_sequence_date_range'):
                range_date = fields.Datetime.from_string(date_range or self._context.get('ir_sequence_date_range'))

            sequences = {
                'year': '%Y', 'month': '%m', 'day': '%d', 'y': '%y', 'doy': '%j', 'woy': '%W',
                'weekday': '%w', 'h24': '%H', 'h12': '%I', 'min': '%M', 'sec': '%S'
            }
            res = {}
            for key, format in sequences.items():
                res[key] = effective_date.strftime(format)
                res['range_' + key] = range_date.strftime(format)
                res['current_' + key] = now.strftime(format)
            account_fiscal_year = self.env['ir.model'].sudo().search([('model', '=', 'account.fiscal.year')], limit=1)
            if account_fiscal_year:
                fiscal_year = self.env['account.fiscal.year'].search([('date_from','<=',effective_date.strftime('%Y-%m-%d')),
                                                                      ('date_to','>=',effective_date.strftime('%Y-%m-%d'))], limit=1)
                default_fiscal_year = effective_date.strftime('%y') + (effective_date + relativedelta(years=1)).strftime('%y')
                res['fiscal_range'] = fiscal_year.name if fiscal_year else default_fiscal_year
            return res

        self.ensure_one()
        d = _interpolation_dict()
        try:
            interpolated_prefix = _interpolate(self.prefix, d)
            interpolated_suffix = _interpolate(self.suffix, d)
        except (ValueError, TypeError):
            raise UserError(_('Invalid prefix or suffix for sequence “%s”', self.name))
        return interpolated_prefix, interpolated_suffix