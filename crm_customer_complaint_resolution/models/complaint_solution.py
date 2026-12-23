from odoo import models, fields, api


class ComplaintSolution(models.Model):
    _name = "complaint.solution"
    _inherit = ['mail.thread']
    _description = "Solution"

    name = fields.Char('Name', required=True)