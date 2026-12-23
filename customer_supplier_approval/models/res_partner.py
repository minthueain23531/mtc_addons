# -*- coding: utf-8 -*-
from odoo import fields, models, _
from odoo.exceptions import ValidationError


class ResPartner(models.Model):
    """ This class inherited to add some extra fields and functions in the
        Partner """
    _inherit = 'res.partner'

    customer_supplier = fields.Char(string="Customer Supplier Id",
                                    domain="[('state', '=', 'validated')]",
                                    help="Unique id for partners")
    is_hide_button = fields.Boolean(default=False,
                                    string='Hide Approve Button',
                                    help="TChecking the box enables to hide "
                                         "the approve button")
    is_hide_button_validate = fields.Boolean(default=False,
                                             string='Hide Validate Button',
                                             help="This boolean field is used "
                                                  "to hide the Validate button"
                                             )
    is_set_validate = fields.Boolean(default=False, string='Set Validate', compute='_compute_set_validate_button')
    state = fields.Selection([('draft', 'Draft'), ('validated', 'Validated'),
                              ('approved', 'Approved')], default='draft',
                             string='Status',
                             help="The status of contacts")
    # _sql_constraints = [
    #     ('id_uniq', 'unique (customer_supplier)', 'The partner id unique !')
    # ]

    def action_validate(self):
        """  Method of button validate to validate customer or supplier """
        for rec in self:
            rec.is_hide_button_validate = True
            rec.write({'state': 'validated'})

    def action_approve(self):
        """ Method of button approve to approve customer or supplier """
        for rec in self:
            rec.is_hide_button = True
            rec.write({'state': 'approved'})

    def _compute_set_validate_button(self):
        for rec in self:
            if rec.env.user.has_group('customer_supplier_approval.allow_set_to_validate_partner'):
                rec.is_set_validate = True
            else:
                rec.is_set_validate = False

    def action_set_to_validate(self):
        for rec in self:
            if rec.state == 'approved':
                rec.is_hide_button_validate = True
                rec.is_hide_button = False
                rec.write({'state': 'validated'})

    def write(self, values):
        """ To raise validation error when validator changes the state"""
        if 'state' in values:
            new_state = values.get('state')
            if new_state == 'approved' or self.state == 'approved':
                if not self.env.user.has_group(
                        'customer_supplier_approval.'
                        'customer_supplier_approval_group_approval'):
                    raise ValidationError(
                        _("Only Manager can perform that move!"))
            if new_state == 'validated' or self.state == 'draft':
                if not self.env.user.has_group(
                        'customer_supplier_approval.'
                        'customer_supplier_approval_group_validation'):
                    raise ValidationError(
                        _("Only Managers can perform that move!"))
        return super().write(values)
