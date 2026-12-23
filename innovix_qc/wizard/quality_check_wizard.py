# -*- coding: utf-8 -*-
from odoo import fields, models,_,api
from odoo.exceptions import ValidationError
from odoo.tools import html2plaintext


class QualityCheckWizard(models.TransientModel):
    _inherit = 'quality.check.wizard'

    root_cause = fields.Char(string='Root Cause')
    issue_type = fields.Char(string='Issue Type')
    measure_no = fields.Char(string='Measure')
    number = fields.Char('Old Number')
    check_number = fields.Integer(string='Number')
    inspection_type = fields.Selection(
        [('mill_test', 'Mill Test'), ('visual', 'Visual'), ('detailed', 'Detailed')],
        string="Inspection Type",
        related='current_check_id.point_id.inspection_type',
        store=True,
    )
    picking_id = fields.Many2one(
        comodel_name='stock.picking',
        string='Picking',
        related='current_check_id.picking_id',
        readonly=True,
    )
    move_line_id = fields.Many2one(
        comodel_name='stock.move.line',
        string='Products',
        required=False,
    )
    is_lot_product = fields.Boolean(
        string="Is Lot Product",
        compute="_compute_is_lot_product",
    )
    failure_message_text = fields.Text(
        string="Failure Message",
        compute="_compute_failure_message_text",
    )

    @api.depends('current_check_id.failure_message')
    def _compute_failure_message_text(self):
        for wizard in self:
            wizard.failure_message_text = html2plaintext(
                wizard.current_check_id.failure_message or ''
            )

    @api.depends("product_id", "product_id.tracking")
    def _compute_is_lot_product(self):
        for line in self:
            line.is_lot_product = line.product_id.tracking == "lot"

    def _update_quality_check(self, quality_update_dict):
        self.current_check_id.write(quality_update_dict)

    def _set_picking_inspection_time(self):
        today = fields.Date.context_today(self)
        for wizard in self:
            check = wizard.current_check_id
            picking = check.picking_id
            product = check.product_id
            inspection_type = check.point_id.inspection_type or 'mill_test'
            if not picking or not product or check.quality_check_step != 1:
                continue

            qc_item_lines = picking.qc_check_items_line.filtered(
                lambda line: line.move_line_id.product_id == product
                and line.inspection_type == inspection_type
            )
            empty_inspection_lines = qc_item_lines.filtered(lambda line: not line.inspection_time)
            if empty_inspection_lines:
                empty_inspection_lines.write({'inspection_time': today})
                continue

            if qc_item_lines:
                continue

            move_line = picking.move_line_ids.filtered(lambda line: line.product_id == product)[:1]
            if move_line:
                self.env['qc.check.items'].create({
                    'picking_id': picking.id,
                    'move_line_id': move_line.id,
                    'inspection_type': inspection_type,
                    'inspection_time': today,
                })

    def _check_number(self):
        if self.inspection_type == 'visual' and self.check_number <= 0:
            raise ValidationError(_('Please fill number.'))

    def _check_lot(self):
        if self.inspection_type in ['detailed'] and self.is_lot_product == True and not self.move_line_id:
            raise ValidationError(_('Please fill product lot number.'))

    def get_default_product_lot(self):
        move_line_id = self.env['stock.move.line'].search(
            [
                ('picking_id','=',self.picking_id.id),
                ('product_id','=',self.product_id.id),
            ]
        )[0].id
        return move_line_id

    def do_pass(self):
        move_line_id = self.move_line_id.id or self.get_default_product_lot()
        quality_update_dict = {
            'root_cause': self.root_cause,
            'issue_type': self.issue_type,
            'measure_no': self.measure_no,
            'number': self.number,
            'check_number': self.check_number,
            'move_line_id': move_line_id,

        }
        self._check_number()
        self._check_lot()
        self._update_quality_check(quality_update_dict)
        res = super().do_pass()
        self._set_picking_inspection_time()
        return res

    def do_fail(self):
        move_line_id = self.move_line_id.id or self.get_default_product_lot()
        quality_update_dict = {
            'root_cause': self.root_cause,
            'issue_type': self.issue_type,
            'measure_no': self.measure_no,
            'number': self.number,
            'check_number': self.check_number,
            'move_line_id':move_line_id,
        }
        self._check_number()
        self._check_lot()
        self._update_quality_check(quality_update_dict)
        res = super().do_fail()
        self._set_picking_inspection_time()
        return res

    def not_applicable(self):
        move_line_id = self.move_line_id.id or self.get_default_product_lot()
        quality_update_dict = {
            'root_cause': self.root_cause,
            'issue_type': self.issue_type,
            'measure_no': self.measure_no,
            'number': self.number,
            'check_number': self.check_number,
            'not_applicable': True,
            'move_line_id': move_line_id,
        }
        self._update_quality_check(quality_update_dict)
        self._set_picking_inspection_time()
        return self.action_generate_next_window()
