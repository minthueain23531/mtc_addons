from odoo import models, fields, api


class MaintenanceEquipment(models.Model):
    _inherit = 'maintenance.equipment'
    _description = 'Maintenance Equipment'

    equipment_type = fields.Selection(
        [('calibration', 'Calibration'), ('verification', 'Verification')],
        ondelete={'calibration': 'set default', 'verification': 'set default'}
    )
    brand_id = fields.Many2one('equipment.brand', string='Brand')
    model_id = fields.Many2one('equipment.model', string='Model')
    measurement_type = fields.Many2one('measurement.type', string='Type Of Measurements')
    calibration_verification_date = fields.Date(string='Calibration/Verification Date')
    calibration_verification_frequency = fields.Float(string='Calibration/Verification Frequency')

