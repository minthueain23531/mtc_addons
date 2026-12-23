# -*- coding: utf-8 -*-
from odoo import api, fields, models


class StockLocation(models.Model):
    _inherit = 'stock.location'

    usage_location = fields.Boolean('Is a Usage Location?', default=False, help='Check this box to allow using this location to put usage goods.')