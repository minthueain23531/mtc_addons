from odoo import api, fields, models, _


class QcCheckItems(models.Model):
    _name = 'qc.check.items'
    _description = "QC Check Items"

    move_line_id = fields.Many2one('stock.move.line', string="Items", domain="[('picking_id', '=', picking_id)]", required=True)
    aql_level = fields.Char('AQL Level')
    aql_limit = fields.Char('AQL Limit')
    inspection_time = fields.Date('Inspection Time')
    inspection_start_date = fields.Datetime(
        string='Inspection Start Date',
        required=False)
    inspection_end_date = fields.Datetime(
        string='Inspection End Date',
        required=False)
    time_humidity = fields.Char('Humidity')
    port_of_discharge = fields.Char('Port Of Discharge')
    vessel_name = fields.Char('Vessel Name')
    actual_take_out_date = fields.Char('Actual Take Out Date')
    picking_id = fields.Many2one('stock.picking', string="Picking")
    inspect_qty = fields.Char(string="Inspect Qty")
    load_line = fields.Char('Load Line')
    defect_qty_per = fields.Integer('Defect Qty',compute="_compute_defect_qty")
    defect_type = fields.Char('Defect Type')
    remark = fields.Char('Remark')
    inspection_type = fields.Selection(
        [('mill_test', 'Mill Test'), ('visual', 'Visual'), ('detailed', 'Detailed')],
        string="Inspect. Type",
        default='visual',
        required=True,
    )
    sample_size = fields.Char(
        string='Sample Size',
        required=False)
    accept_point = fields.Char(
        string='Accept Point',
        required=False)
    reject_point = fields.Char(
        string='Reject Point',
        required=False)
    inspection_level = fields.Char(
        string='Inspection Level',
        required=False)

    @api.depends('inspection_type','picking_id','move_line_id.product_id','move_line_id')
    def _compute_defect_qty(self):
        for rec in self:
            rec.defect_qty_per = 0
            if rec.inspection_type == 'visual':

                checks = rec.env['quality.check'].search(
                    [
                        ('picking_id', '=', rec.picking_id.id),
                        ('inspection_type', '=', rec.inspection_type),
                        ('move_line_id', '=', rec.move_line_id.id),
                        ('move_line_id.product_id', '=', rec.move_line_id.product_id.id),
                        ('quality_state', '=', 'fail'),
                        ('quality_check_step', '=', 1),
                    ]
                )
                for check in checks:
                    rec.defect_qty_per += check.check_number


class StockPicking(models.Model):
    _inherit = 'stock.picking'

    qc_check_items_line = fields.One2many('qc.check.items', 'picking_id', string="QC Check Lines")

    def get_qc_item_checks(self, product_id, inspection_type='visual'):
        if product_id:
            return self.qc_check_items_line.filtered(lambda x: x.move_line_id.product_id == product_id and x.inspection_type == inspection_type)
        return {}
