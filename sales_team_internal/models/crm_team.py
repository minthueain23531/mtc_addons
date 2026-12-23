from odoo import api, fields, models, _
from odoo.exceptions import UserError


class CrmTeam(models.Model):
    _inherit = "crm.team"

    employee_member_ids = fields.Many2many(
        'hr.employee',
        'crm_team_hr_employee_rel',
        'team_id',
        'employee_id',
        string="Employee Members",
        help="Employees who are part of this Sales Team."
    )
    sales_channel_ids = fields.Many2many('sale.channel', string='Sales Channels', tracking=True)
    pricelist_id = fields.Many2one('product.pricelist', 'Price List', required=True)
    code =fields.Char(string='Code')
