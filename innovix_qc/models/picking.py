from odoo import api, fields, models, _
from odoo.exceptions import ValidationError
from odoo.tools import float_is_zero


class StockPicking(models.Model):
    _inherit = 'stock.picking'

    need_quality_check = fields.Boolean(default=False, tracking=True)
    skip_quality_check = fields.Boolean(string="Skip QC", default=False, tracking=True)
    quality_check_status = fields.Selection(
        [
            ('ready', 'Ready'),
            ('done', 'Done'),
        ],
        string="QC Status",
        store=True,
    )
    visual_qc_status = fields.Selection(
        [
            ('none', 'Pass'),
            ('ready', 'Ready'),
            ('in_progress', 'In Progress'),
            ('done', 'Done'),
        ],
        string="QC Status (Visual)",
        compute="_compute_quality_check_status",
        store=True,
    )
    detail_qc_status = fields.Selection(
        [
            ('none', 'Pass'),
            ('ready', 'Ready'),
            ('in_progress', 'In Progress'),
            ('done', 'Done'),
        ],
        string="QC Status (Detail)",
        compute="_compute_quality_check_status",
        store=True,
    )

    mill_test_status = fields.Selection(
        [
            ('none', 'Pass'),
            ('ready', 'Ready'),
            ('in_progress', 'In Progress'),
            ('done', 'Done'),
        ],
        string="QC Status (Mill Test)",
        compute="_compute_quality_check_status",
        store=True,
    )
    is_pass = fields.Boolean(
        string='Is Pass',
        compute='_compute_pass_percentage',
        store=True,
    )
    qc_approval_stage = fields.Selection(
        [
            ('none', 'Not Approved'),
            ('mill_test', 'Mill Test'),
            ('visual', 'Visual'),
            ('detailed', 'Detailed'),
        ],
        string='QC Approval',
        default='none',
        copy=False,
    )

    _qc_approval_order = ['none', 'mill_test', 'visual', 'detailed']

    _qc_approval_map = {
        'mill_test': ('mill_test', 'mill_test_status', 'Mill Test'),
        'visual': ('visual', 'visual_qc_status', 'Visual'),
        'detailed': ('detailed', 'detail_qc_status', 'Detailed'),
    }

    def _qc_stage_approved(self, stage):
        """Return True if the given QC stage (and every earlier one) is approved."""
        self.ensure_one()
        current = self._qc_approval_order.index(self.qc_approval_stage or 'none')
        return current >= self._qc_approval_order.index(stage)

    def _qc_stage_approve(self, stage):
        """Mark the given QC stage as approved, keeping the furthest stage reached."""
        for rec in self:
            current = rec._qc_approval_order.index(rec.qc_approval_stage or 'none')
            if rec._qc_approval_order.index(stage) > current:
                rec.qc_approval_stage = stage

    @api.depends(
        'check_ids',
        'check_ids.quality_state',
        'picking_type_id',
        'state',
        'check_ids.not_applicable'
    )
    def _compute_pass_percentage(self):
        for picking in self:
            picking.is_pass = False

            lines = picking.check_ids
            if not lines:
                continue
            pass_record = lines.filtered(
                lambda x: x.quality_state == 'pass' and x.not_applicable == False
            )
            pass_percentage = (len(pass_record)/len(lines))*100
            if pass_percentage >= 40:
                picking.is_pass = True



    def button_validate(self):
        for rec in self:
            if rec.detail_qc_status not in ['done'] and rec.check_ids and not rec.skip_quality_check and rec.need_quality_check:
                raise ValidationError('Quality Checks Pending..')
        return super(StockPicking, self).button_validate()

    @api.onchange('skip_quality_check')
    def set_data_qc_check(self):
        for rec in self:
            if rec.skip_quality_check:
                rec.need_quality_check = False

    @api.depends('check_ids', 'check_ids.quality_state', 'picking_type_id', 'state','check_ids.not_applicable')
    def _compute_quality_check_status(self):
        for rec in self:
            mill_test = visual_status = detail_status = ''
            if rec.check_ids:
                # For Mill Test QC status
                ori_mill_test = rec.check_ids.filtered(
                    lambda x: x.point_id.inspection_type == 'mill_test' and not x.point_id.is_view)
                mill_test_1 = rec.check_ids.filtered(
                    lambda x: x.quality_state == 'none' and x.not_applicable == False and x.point_id.inspection_type == 'mill_test' and not x.point_id.is_view)
                if len(ori_mill_test) == len(mill_test_1):
                    mill_test = 'ready'
                else:
                    mill_test_2 = rec.check_ids.filtered(
                        lambda x: ( x.quality_state == 'none' and x.not_applicable == True and x.point_id.inspection_type == 'mill_test' and not x.point_id.is_view ) or (x.quality_state !='none' and x.not_applicable == False) and x.point_id.inspection_type == 'mill_test' and not x.point_id.is_view
                    )
                    if len(mill_test_2) != len(ori_mill_test):
                        mill_test = 'in_progress'
                    else:
                        mill_test = 'done'

                if mill_test == 'done':
                    visual_check = rec.check_ids.filtered(
                        lambda x: x.point_id.inspection_type == 'visual' and not x.point_id.is_view
                    )
                    if not visual_check:
                        visual_status = ''
                    else:
                        visual_status = 'ready'

                if visual_status != '':
                    ori_v_check = rec.check_ids.filtered(
                        lambda x: x.point_id.inspection_type == 'visual' and not x.point_id.is_view)
                    v_check_1 = rec.check_ids.filtered(
                        lambda x: x.quality_state == 'none' and x.not_applicable == False and x.point_id.inspection_type == 'visual' and not x.point_id.is_view)
                    if len(ori_v_check) == len(v_check_1):
                        visual_status = 'ready'
                    else:
                        v_check_2 = rec.check_ids.filtered(
                            lambda x: (
                                                  x.quality_state == 'none' and x.not_applicable == True and x.point_id.inspection_type == 'visual' and not x.point_id.is_view) or (
                                                  x.quality_state != 'none' and x.not_applicable == False) and x.point_id.inspection_type == 'visual' and not x.point_id.is_view
                        )
                        if len(v_check_2) != len(ori_v_check):
                            visual_status = 'in_progress'
                        else:
                            visual_status = 'done'
                            mill_test = 'done'

                if visual_status == 'done':
                    d_check = rec.check_ids.filtered(
                        lambda x: x.point_id.inspection_type == 'detailed' and not x.point_id.is_view)
                    if not d_check:
                        detail_status = ''
                    else:
                        detail_status = 'ready'

                if detail_status != '':
                    ori_d_check = rec.check_ids.filtered(
                        lambda x: x.point_id.inspection_type == 'detailed' and not x.point_id.is_view)
                    d_check_1 = rec.check_ids.filtered(
                        lambda x: x.quality_state == 'none' and x.not_applicable == False and x.point_id.inspection_type == 'detailed' and not x.point_id.is_view)
                    if len(ori_d_check) == len(d_check_1) and len(ori_d_check):
                        detail_status = 'ready'
                    else:
                        d_check_2 = rec.check_ids.filtered(
                            lambda x: ( x.quality_state == 'none' and x.not_applicable == True and x.point_id.inspection_type == 'detailed' and not x.point_id.is_view ) or (x.quality_state !='none' and x.not_applicable == False) and x.point_id.inspection_type == 'detailed' and not x.point_id.is_view)
                        if len(ori_d_check) != len(d_check_2):
                            detail_status = 'in_progress'
                        else:
                            detail_status = 'done'
                            visual_status = 'done'

            rec.mill_test_status = mill_test
            rec.visual_qc_status = visual_status
            rec.detail_qc_status = detail_status

    # @api.depends('check_ids', 'check_ids.quality_state', 'picking_type_id', 'state')
    # def _compute_quality_check_status_old(self):
    #     for rec in self:
    #         visual_status = detail_status = 'none'
    #         if rec.check_ids:
    #             ori_v_check = rec.check_ids.filtered(lambda x: x.point_id.inspection_type == 'visual' and not x.point_id.is_view)
    #             v_check_1 = rec.check_ids.filtered(lambda x: x.quality_state == 'none' and x.point_id.inspection_type == 'visual' and not x.point_id.is_view)
    #             if len(ori_v_check) == len(v_check_1):
    #                 visual_status = 'ready'
    #             else:
    #                 v_check_2 = rec.check_ids.filtered(lambda x: x.quality_state != 'none' and x.point_id.inspection_type == 'visual' and not x.point_id.is_view)
    #                 if len(v_check_2) != len(ori_v_check):
    #                     visual_status = 'in_progress'
    #                 else:
    #                     visual_status = 'done'
    #             if visual_status == 'done':
    #                 d_check = rec.check_ids.filtered(lambda x: x.point_id.inspection_type == 'detailed' and not x.point_id.is_view)
    #                 if not d_check:
    #                     detail_status = ''
    #             if detail_status != '':
    #                 ori_d_check = rec.check_ids.filtered(lambda x: x.point_id.inspection_type == 'detailed' and not x.point_id.is_view)
    #                 d_check_1 = rec.check_ids.filtered(lambda x: x.quality_state == 'none' and x.point_id.inspection_type == 'detailed' and not x.point_id.is_view)
    #                 if len(ori_d_check) == len(d_check_1):
    #                     detail_status = 'ready'
    #                 else:
    #                     d_check_2 = rec.check_ids.filtered(lambda x: x.quality_state != 'none' and x.point_id.inspection_type == 'detailed' and not x.point_id.is_view)
    #                     if len(ori_d_check) != len(d_check_2):
    #                         detail_status = 'in_progress'
    #                     else:
    #                         detail_status = 'done'
    #                         visual_status = 'done'
    #         rec.visual_qc_status = visual_status
    #         rec.detail_qc_status = detail_status

    # @api.depends('quality_check_todo')
    # def _compute_quality_check_status(self):
    #     for picking in self:
    #         if not picking.check_ids:
    #             picking.quality_check_status = False
    #         else:
    #             picking.quality_check_status = (
    #                 'ready' if picking.quality_check_todo else 'done'
    #             )

    def _check_for_quality_checks(self):
        if self.need_quality_check and not self.skip_quality_check:
            return super(StockPicking, self)._check_for_quality_checks()
        return None

    def action_open_quality_control(self):
        if not self.move_ids_without_package:
            return False
        return {
            "type": "ir.actions.act_window",
            "name": _("Print Control"),
            "res_model": "quality.print.control",
            "view_mode": "form",
            # "res_id": self.id,
            'context': {
                'default_product_ids': [(6, 0, [i.product_id.id for i in self.move_ids_without_package] )] if self.move_ids_without_package else None,
                'default_product_id': self.move_ids_without_package[0].product_id.id,
                'default_partner_name': self.partner_id.name,
                'default_date': self.scheduled_date,
                'default_print_type': 'Inbound' if self.picking_type_id.code == 'incoming' else 'OutBound',
            },
            "target": "new",
            "views": [
                (
                    self.env.ref(
                        "innovix_qc.quality_print_control_wizard_view"
                    ).id,
                    "form",
                )
            ],
        }

    def need_to_check_quality(self):
        for rec in self:
            rec.need_quality_check = True

    def _action_qc_approve(self, inspection_type):
        stage, status_field, stage_label = self._qc_approval_map[inspection_type]
        stage_label = _(stage_label)
        for rec in self:
            if rec._qc_stage_approved(stage):
                continue
            if rec[status_field] != 'done':
                raise ValidationError(
                    _('%s QC check is not completed yet for %s.') % (stage_label, rec.name)
                )
            rec._qc_stage_approve(stage)
            rec.message_post(body=_('%s QC check approved.') % stage_label)

    def action_mill_test_qc_approve(self):
        self._action_qc_approve('mill_test')

    def action_visual_qc_approve(self):
        self._action_qc_approve('visual')

    def action_detail_qc_approve(self):
        self._action_qc_approve('detailed')

    def _compute_check(self):
        for picking in self:
            todo = False
            fail = False
            checkable_products = picking.move_line_ids.filtered(lambda ml: not float_is_zero(ml.quantity, precision_rounding=ml.product_uom_id.rounding)).mapped('product_id')
            for check in picking.check_ids:
                if check.quality_state == 'none' and check.not_applicable == False and (check.product_id in checkable_products or check.measure_on == 'operation'):
                    todo = True
                elif check.quality_state == 'none' and check.not_applicable == True and (check.product_id in checkable_products or check.measure_on == 'operation'):
                    todo = False
                elif check.quality_state == 'fail':
                    fail = True
                if fail and todo:
                    break
            picking.quality_check_fail = fail
            picking.quality_check_todo = todo

