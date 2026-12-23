from odoo import api, fields, models, _, tools


class AccountJournal(models.Model):
    _inherit = 'account.journal'

    sequence_format = fields.Selection([
        ('seq_format_1', 'Jr Code Tax Code Fiscal Year Seq05 (Eg: INVA252600001)'),
        ('seq_format_2', 'Jr Code Fiscal Year Seq05 (Eg: INV252600001)'),
    ], string='Sequence Format')
    refund_initial_code = fields.Char(string='Refund Initial Code', default="R")
    payment_initial_code = fields.Char(string="Payment Initial Code", default="P")
