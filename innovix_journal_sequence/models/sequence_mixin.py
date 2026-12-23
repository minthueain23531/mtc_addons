# -*- coding: utf-8 -*-

from odoo import api, fields, models, _
from odoo.exceptions import ValidationError
from odoo.tools.misc import format_date
from odoo.tools import frozendict

import re
from collections import defaultdict
from psycopg2 import sql
from datetime import date

_sequence_format_1_regex = r'^(?P<prefix1>[A-Za-z0-9]{1,9})(?P<prefix2>[A-Z]{1})(?P<prefix3>\d{4})(?P<seq>\d+)(?P<suffix>\D*?)$'
# _sequence_format_2_regex = r'^(?P<prefix1>[A-Za-z0-9]{1,9})(?P<prefix2>\d{4})(?P<seq>\d+)(?P<suffix>\D*?)$'
_sequence_format_2_regex = r'^(?P<prefix1>[A-Za-z0-9]{1,10}?)(?P<prefix2>\d{4})(?P<seq>\d+)(?P<suffix>\D*?)$'


class SequenceMixin(models.AbstractModel):

    _inherit = 'sequence.mixin'

    # Unfortunately we overwrite this function to add new sequence format.
    def _get_sequence_format_param(self, previous):
        """Get the python format and format values for the sequence.

        :param previous: the sequence we want to extract the format from
        :return tuple(format, format_values):
            format is the format string on which we should call .format()
            format_values is the dict of values to format the `format` string
            ``format.format(**format_values)`` should be equal to ``previous``
        """
        sequence_number_reset = self._deduce_sequence_number_reset(previous)
        regex = self._sequence_fixed_regex
        sequence_format = self.journal_id.sequence_format
        if previous != '/' and sequence_format in ['seq_format_1']:
            regex = _sequence_format_1_regex
        elif previous != '/' and sequence_format in ['seq_format_2']:
            regex = _sequence_format_2_regex
        elif sequence_number_reset == 'year':
            regex = self._sequence_yearly_regex
        elif sequence_number_reset == 'year_range':
            regex = self._sequence_year_range_regex
        elif sequence_number_reset == 'month':
            regex = self._sequence_monthly_regex
        elif sequence_number_reset == 'year_range_month':
            regex = self._sequence_year_range_monthly_regex
        is_match = re.match(regex, previous)
        if not is_match:
            raise ValidationError('Sequence and REGX is not matched.')

        format_values = re.match(regex, previous).groupdict()
        format_values['seq_length'] = len(format_values['seq'])
        format_values['year_length'] = len(format_values.get('year') or '')
        format_values['year_end_length'] = len(format_values.get('year_end') or '')
        if not format_values.get('seq') and 'prefix1' in format_values and 'suffix' in format_values:
            # if we don't have a seq, consider we only have a prefix and not a suffix
            format_values['prefix1'] = format_values['suffix']
            format_values['suffix'] = ''
        for field in ('seq', 'year', 'month', 'year_end'):
            format_values[field] = int(format_values.get(field) or 0)

        placeholders = re.findall(r'\b(prefix\d|seq|suffix\d?|year|year_end|month)\b', regex)
        format = ''.join(
            "{seq:0{seq_length}d}" if s == 'seq' else
            "{month:02d}" if s == 'month' else
            "{year:0{year_length}d}" if s == 'year' else
            "{year_end:0{year_end_length}d}" if s == 'year_end' else
            "{%s}" % s
            for s in placeholders
        )
        return format, format_values

    def _must_check_constrains_date_sequence(self):
        return False
