# -*- coding: utf-8 -*-
from odoo import api, fields, models


class AccountJournal(models.Model):
    _inherit = 'account.journal'

    is_contra_journal = fields.Boolean('Is a Contra Journal?')
