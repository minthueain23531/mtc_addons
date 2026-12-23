from odoo import api, fields, models


class ResConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'

    contra_journal_id = fields.Many2one('account.journal', 'Contra Journal', related='company_id.contra_journal_id', readonly=False)


class ResCompany(models.Model):
    _inherit = "res.company"

    contra_journal_id = fields.Many2one('account.journal', 'Contra Journal')
