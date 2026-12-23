from odoo import models,fields,api


class AccountJournal(models.Model):
    _inherit = 'account.journal'

    is_return_journal = fields.Boolean(string='Return Journal')
    is_opening_journal = fields.Boolean(string='Opening Journal')


class AccountMove(models.Model):
    _inherit = 'account.move'

    is_opening_journal = fields.Boolean(
        string='Opening Journal',
        related='journal_id.is_opening_journal',
        store=True,
    )

    def is_pass_custom(self):
        return True

    def _search_default_journal(self):
        journal = super()._search_default_journal()
        if self.is_pass_custom():
            journal_types = self._get_valid_journal_types()
            domain = [
                *self.env['account.journal']._check_company_domain(self.company_id or self.env.company),
                ('type', 'in', journal_types),
                ]
            domain += self.get_custom_jr_domain()
            print ("Pass Custom Domain===>", domain)
            refund_jr = self.env['account.journal'].search(domain, limit=1)
            if refund_jr:
                journal = refund_jr

        return journal

    def get_custom_jr_domain(self):
        domain = []
        if self.move_type in ['out_refund', 'in_refund']:
            domain += [('is_return_journal', '=', True)]
        return domain
