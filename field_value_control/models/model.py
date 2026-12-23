# -*- coding: utf-8 -*-
from odoo import models, api
from typing import Literal
from odoo.api import Self, ValuesType


class BaseModel(models.AbstractModel):
    _inherit = 'base'

    @api.model_create_multi
    def create(self, vals_list: list[ValuesType]) -> Self:
        """
        Multi-record create method with field validation.
        Runs field_value_control_checker for all incoming records
        before calling the original create method.
        """
        # Validate the incoming values
        if hasattr(self, 'field_value_control_checker'):
            self.field_value_control_checker(vals_list)

        # Call super to actually create the records
        records = super(BaseModel, self).create(vals_list)
        return records

    def write(self, vals: ValuesType) -> Literal[True]:
        self.field_value_control_checker(vals)
        res = super(BaseModel, self).write(vals)
        return res

    def field_value_control_checker(self, vals):
        # Check vals type
        vals = self.check_valid_vals(vals)
        if vals:
            check_1_ids = self.env['field.value.control.line'].sudo().search([
                ('control_id', '!=', None),
                ('model_id.model', '=', self._name),
            ])
            check_1_ids = check_1_ids.filtered(
                lambda x: not x.control_id.user_ids or self.env.user in x.control_id.user_ids)
            if check_1_ids:
                for val in vals:
                    if val:
                        # Get Key & Value
                        for key, value in val.items():
                            # if value:
                            # Check Field Name
                            check_2_ids = check_1_ids.filtered(lambda x: x.field_id.name == key)
                            if check_2_ids:
                                check_2_ids.check(value, key)

    def check_valid_vals(self, vals):
        if isinstance(vals, list) and all(isinstance(v, dict) for v in vals):
            return vals
        elif isinstance(vals, dict):
            return [vals]
        else:
            return []
