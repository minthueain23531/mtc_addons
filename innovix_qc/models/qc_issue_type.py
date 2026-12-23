from odoo import api, fields, models


class QcCheckType(models.Model):
    _name = 'qc.issue.type'
    _description = 'QC Issue Type'

    name = fields.Char('Name', required=True)
    sr = fields.Integer('Sr.', required=True)

    def get_issue_types(self, domain=[]):
        return [{'name': i.name, 'sr': i.sr, 'id': i.id} for i in self.search(domain, order='sr')]
