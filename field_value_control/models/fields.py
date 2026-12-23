from odoo import api, fields, models, _
from odoo.exceptions import ValidationError,UserError
from datetime import timedelta, datetime, date
import operator as op

# retrieve field types defined by the framework only (not extensions)
FIELD_TYPES = [(key, key.upper()) for key in sorted(fields.Field.by_type)]

ALLOW_FIELD_TYPE = ['date', 'datetime', 'float', 'integer', 'boolean', 'char', 'text', 'monetary']

FILTERED_FIELD_TYPES = [(key, key.upper()) for key in sorted(fields.Field.by_type) if key in ALLOW_FIELD_TYPE]

OPERATOR_SELECTION = [
        ('equal', '='),
        ('not_equal', '!='),
        ('greater', '>'),
        ('greater_equal', '>='),
        ('less', '<'),
        ('less_equal', '<='),
        ('between', 'is between'),
        ('contains', 'contains'),
        ('not_contains', 'does not contain'),
        ('is_set', 'is set'),
        ('is_not_set', 'is not set'),
        ('back_date', 'Back Date'),
]

ALLOW_OPERATOR = ['back_date','equal','not_equal','greater','greater_equal','less',
                  'less_equal','is_set','is_not_set', 'contains', 'not_contains']

OPERATORS = {
    'equal': op.eq,
    'not_equal': op.ne,
    'greater': op.gt,
    'greater_equal': op.ge,
    'less': op.lt,
    'less_equal': op.le
}


class FieldsValueControl(models.Model):
    _name = "field.value.control"
    _description = "Field Value Control"

    name = fields.Char('Description')
    active = fields.Boolean('Active', default=True)
    user_ids = fields.Many2many('res.users', string="Users")
    line_ids = fields.One2many('field.value.control.line', 'control_id', string="Line")
    ttype = fields.Selection(selection=FILTERED_FIELD_TYPES, string='Field Type', required=True)

    @api.constrains('ttype')
    def constrains_check_value(self):
        if self.ttype not in ALLOW_FIELD_TYPE:
            raise ValidationError('Field Type Not Yet Supported')


class FieldsValue(models.Model):
    _name = "field.value.control.line"
    _description = "Field Value Control Line"

    model_id = fields.Many2one('ir.model', 'Model')
    model_name = fields.Char(string='Model Name', related='model_id.model', readonly=True, store=True)
    field_id = fields.Many2one('ir.model.fields', string='Field')
    ttype = fields.Selection(selection=FIELD_TYPES, string='Field Type', related='control_id.ttype', readonly=True, store=True)
    control_id = fields.Many2one('field.value.control', string="Control")
    value = fields.Char('Value')
    operator = fields.Selection(selection=OPERATOR_SELECTION, string='Operator')
    msg = fields.Char('Msg', default="Show your Message...")
    is_active = fields.Boolean('Active', default=True)

    @api.constrains('operator')
    def constrains_check_value(self):
        for rec in self:
            if rec.operator not in ALLOW_OPERATOR:
                raise ValidationError('Field Type Not Yet Supported')

    def check(self, value, key):
        for rec in self.filtered('is_active'):
            if rec.control_id.ttype in ['date', 'datetime'] and rec.operator in ['back_date']:
                # date, datetime check
                rec.check_backdate(rec.value, value)
            elif (rec.control_id.ttype in ['float', 'integer', 'monetary'] and rec.operator in
                  ['equal','not_equal','greater','greater_equal','less','less_equal']):
                    # numeric value check
                    value, update_value = rec.check_numeric(rec.value, value)
                    rec.check_by_operator_function(value, update_value, rec.operator, key)
            elif rec.control_id.ttype in ['boolean'] and rec.operator in ['equal','not_equal']:
                # boolean check
                value, update_value = rec.check_boolean(rec.value, value)
                rec.check_by_operator_function(value, update_value, rec.operator, key)
            elif (rec.control_id.ttype in ['char','text'] and rec.operator in
                ['equal','not_equal','greater','greater_equal','less','less_equal']):
                # char, text check
                value, update_value = rec.check_text(rec.value, value)
                rec.check_by_operator_function(value, len(update_value), rec.operator, key)
            elif rec.control_id.ttype in ['char', 'text'] and rec.operator in ['is_set', 'is_not_set']:
                # char, text precision check
                value, update_value = rec.check_text(rec.value, value, precision=True)
                rec.check_precision(value, update_value, rec.operator, key)
            elif rec.control_id.ttype in ['char', 'text'] and rec.operator in ['contains', 'not_contains']:
                # char, text precision check
                value, update_value = rec.check_text(rec.value, value, precision=True)
                rec.check_inclusion(value, update_value, rec.operator, key)
            else:
                raise UserError("Operator Mismatch in Field Value Control!")

    def check_by_operator_function(self, value, update_value, operator_key, key):
        """Compare the updated value and previous value with operator function"""
        operator_func = OPERATORS.get(operator_key)
        if not operator_func:
            raise ValueError(f"Unsupported operator: {operator_key}")
        check_value = operator_func(update_value, value)
        if not check_value:
            # raise ValidationError(f"Condition Not Met - Condition: {key} {operator_key} {value}")
            raise ValidationError(self.msg)

    def check_precision(self, value, update_value, operator_key, key):
        """Compare the precision of update value and set value"""
        key_dict = {
            'is_set': True,
            'is_not_set': False
        }
        analyze_value = True if update_value == value else False
        if analyze_value is not key_dict[operator_key]:
            # raise ValidationError(f"Condition Not Met - Condition: {key} {operator_key} {value}")
            raise ValidationError(self.msg)

    def check_inclusion(self, value, update_value, operator_key, key):
        """Compare the inclusion of set value in update value"""
        key_dict = {
            'contains': True,
            'not_contains': False
        }
        analyze_value = True if value in update_value else False
        if analyze_value is not key_dict[operator_key]:
            # raise ValidationError(f"Condition Not Met - Condition: {key} {operator_key} {value}")
            raise ValidationError(self.msg)

    def check_text(self, value, update_value, precision=False):
        """Check and convert value"""
        try:
            update_value = str(update_value)
            value = int(value) if not precision else str(value)
        except (TypeError, ValueError):
            raise ValidationError("Invalid Type Configured")
        return value, update_value

    def check_boolean(self, value, update_value):
        """Check and convert value"""
        try:
            update_value = str(update_value).lower()
            value = str(value).lower()
        except (TypeError, ValueError):
            raise ValidationError("Invalid Type Configured")
        if not value.lower() in ['true', 'false']:
            raise ValidationError("Invalid Value Configured")
        return value,update_value

    def check_numeric(self, value, update_value):
        """Check and convert value"""
        try:
            update_value = float(update_value)
            value = float(value)
        except (TypeError, ValueError):
            raise ValidationError("Invalid Numeric Value")
        return value,update_value

    def check_backdate(self, value, update_value):
        # Convert value (may be string) to int
        try:
            back_days = int(value)
        except (TypeError, ValueError):
            raise ValidationError("Backdate limit must be an integer.")

        # Parse write_value string to date
        try:
            update_value = parse_flexible_date(update_value)
        except ValueError:
            raise ValidationError("Invalid date format. Use YYYY-MM-DD.")

        # Get today's date (context-aware)
        today = fields.Date.context_today(self)

        # Compute allowed minimum date
        min_allowed_date = today - timedelta(days=back_days)

        # Check condition
        if update_value < min_allowed_date:
            # raise ValidationError(
            #     f"You can only backdate up to {back_days} day(s). "
            #     f"Minimum allowed date is {min_allowed_date}, "
            #     f"but you entered {update_value}."
            # )
            raise ValidationError(self.msg)

def parse_flexible_date(date_input):
    # Case 1: Already a date (not datetime)
    if isinstance(date_input, date) and not isinstance(date_input, datetime):
        return date_input

    # Case 2: Already a datetime
    if isinstance(date_input, datetime):
        date_input += timedelta(hours=6.5)
        return date_input.date()

    # Case 3: String input
    if isinstance(date_input, str):
        accepted_formats_with_time = [
            "%Y-%m-%d %H:%M:%S",
            "%Y/%m/%d %H:%M:%S",
            "%d-%m-%Y %H:%M:%S",
            "%d/%m/%Y %H:%M:%S",
            "%d.%m.%Y %H:%M:%S",
        ]

        accepted_formats_date_only = [
            "%Y-%m-%d",
            "%Y/%m/%d",
            "%d-%m-%Y",
            "%d/%m/%Y",
            "%d.%m.%Y",
            "%d %b %Y",
            "%d %B %Y",
        ]

        # 👉 First: try formats *with time*
        for fmt in accepted_formats_with_time:
            try:
                dt_value = datetime.strptime(date_input, fmt)
                dt_value += timedelta(hours=6.5)
                return dt_value.date()
            except ValueError:
                pass

        # 👉 Second: try formats *without time*
        for fmt in accepted_formats_date_only:
            try:
                return datetime.strptime(date_input, fmt).date()
            except ValueError:
                pass

    # No valid format found
    raise ValidationError("Schedule Date Required. Please add Schedule Date")


# def parse_flexible_date(date_input):
#     date_input = '2025-11-19 20:08:48'
#     if isinstance(date_input, date) and not isinstance(date_input, datetime):
#         return date_input
#     if isinstance(date_input, datetime):
#         date_input += timedelta(hours=6.5)
#         return date_input.date()
#
#     if isinstance(date_input, str):
#         accepted_formats = [
#             "%Y-%m-%d",             # '2025-07-22'
#             "%Y-%m-%d %H:%M:%S",    # '2025-07-14 15:30:00'
#             "%d-%m-%Y",             # '22-07-2025'
#             "%d/%m/%Y",             # '22/07/2025'
#             "%d.%m.%Y",             # '22.07.2025'
#             "%Y/%m/%d",             # '2025/07/22'
#             "%d %b %Y",             # '22 Jul 2025'
#             "%d %B %Y",             # '22 July 2025'
#         ]
#         for fmt in accepted_formats:
#             try:
#                 return datetime.strptime(date_input, fmt).date()
#             except ValueError:
#                 continue
#
#     raise ValidationError("Schedule Date Required. Please add Schedule Date")

