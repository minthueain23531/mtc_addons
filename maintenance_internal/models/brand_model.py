from odoo import models, fields, api


class EquipmentBrand(models.Model):
    _name = 'equipment.brand'
    _description = 'Equipment Brand'

    name = fields.Char(string='Brand Name', required=True)


class EquipmentModel(models.Model):
    _name = 'equipment.model'
    _description = 'Equipment Model'

    name = fields.Char(string='Model Name', required=True)