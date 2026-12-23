from odoo import api, fields, models


class CrmTeamMember(models.Model):
    _inherit = 'crm.team.member'

    employee_in_teams_ids = fields.Many2many(
        'hr.employee', compute='_compute_employee_in_teams_ids',
        help='UX: Give employee not to add in the currently chosen team to avoid duplicates')
    employee_id = fields.Many2one(
        'hr.employee', string='Salesperson',  # TDE FIXME check responsible field
        check_company=True, index=True, ondelete='cascade', required=True,
        domain="[('share', '=', False), ('id', 'not in', employee_in_teams_ids)]")
    image_1920 = fields.Image("Image", related="employee_id.image_1920", max_width=1920, max_height=1920)
    name = fields.Char(string='Name', related='employee_id.name', readonly=False)
    email = fields.Char(string='Email', related='employee_id.work_email')
    phone = fields.Char(string='Phone', related='employee_id.work_phone')
    mobile = fields.Char(string='Mobile', related='employee_id.mobile_phone')