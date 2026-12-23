# -*- coding: utf-8 -*-

from odoo import fields, models


class ProcurementGroup(models.Model):
    _inherit = 'procurement.group'

    subcontract_resupply_receipt_id = fields.Many2one(
        comodel_name='stock.picking',
        string='Subcontract Resupply Receipt',
        copy=False,
        index=True,
        readonly=True,
    )

