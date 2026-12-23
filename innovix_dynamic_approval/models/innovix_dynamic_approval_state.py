import roman

from odoo import fields, models


class DynamicApprovalState(models.Model):
    _name = 'innovix.dynamic.approval.state'
    _description = 'DynamicApprovalState'

    sequence = fields.Integer(string='Sequence', default=0, readonly=True)
    name = fields.Char(required=True, readonly=True)

    def default_get(self, fields_list):
        defaults = super().default_get(fields_list)
        largest_sequence_number = self.search([], order='sequence desc', limit=1).sequence
        # If there are existing records, increment the largest sequence
        if largest_sequence_number is not None:
            defaults['sequence'] = largest_sequence_number + 1
        else:
            defaults['sequence'] = 1  # Start from 1 if no records exist
        name_suffix = roman.toRoman(defaults['sequence'])
        defaults['name'] = f'Approve {name_suffix}'
        return defaults
