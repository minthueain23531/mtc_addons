# -*- coding: utf-8 -*-

from odoo import models, fields, api, _
from odoo.exceptions import ValidationError,UserError
from datetime import datetime

class StockPicking(models.Model):
    _inherit = 'stock.picking'

    transportation_charges_id = fields.Many2one('transportation.charges', string='Transportation Charge')
    transportation_packing_lists_id = fields.Many2one('packing.lists', string='Packing List', related='transportation_charges_id.packing_lists_id', store=True)
