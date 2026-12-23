from odoo import api, fields, models, _
from odoo.exceptions import ValidationError


class QcChecksGenerate(models.TransientModel):
    _name = 'quality.checks.generate'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _description = "QC Checks Generate"
    _rec_name = "picking_id"

    _stage_order = {
        'mill_test': 1,
        'visual': 2,
        'detailed': 3,
    }

    picking_id = fields.Many2one('stock.picking', string="Picking No.", required=True)
    type = fields.Selection(
        [('mill_test', 'Mill Test'), ('visual', 'Visual'), ('detailed', 'Detailed')],
        string="Inspection Type",
        required=True,
        default='visual',
    )
    quality_check_step = fields.Integer(string="Inspection Count", default=1)
    state = fields.Selection(
        string='State',
        selection=[
            ('draft', 'Draft'),
            ('submitted', 'Submitted'),
            ('approved', 'Approved'),
            ('generated', 'Generated')
        ],
        required=False,
        default='draft',
    )
    stock_move_ids = fields.Many2many(
        comodel_name='stock.move',
        string='Stock Moves',)

    @api.onchange('picking_id')
    def _onchange_picking_id(self):
        self.stock_move_ids = False

    def _get_quality_point(self, product,inspection_type,picking):
        """Get applicable quality point for the product."""
        quality_points_domain = self.env['quality.point'].with_context(inspection_type=inspection_type)._get_domain(
                                                                    product, picking.picking_type_id, measure_on='product')
        quality_points = self.env['quality.point'].sudo().search(quality_points_domain)
        return quality_points

    def check_duplicate_and_generated_records(self):
        self.ensure_one()

        qc_check_generate = self.env['quality.checks.generate']

        duplicate_record = qc_check_generate.search([
            ('id', '!=', self.id),
            ('picking_id', '=', self.picking_id.id),
            ('type', '=', self.type),
            ('quality_check_step', '=', self.quality_check_step),
            ('state', '!=', 'draft'),
        ], limit=1)

        if duplicate_record:
            raise ValidationError(
                _('Duplicate Inspection Records.')
            )

        not_generated_record = qc_check_generate.search([
            ('state', 'in', ('submitted', 'approved')),
            ('picking_id', '=', self.picking_id.id),
        ], limit=1)


        if not_generated_record:
            type_label = dict(self._fields['type'].selection).get(not_generated_record.type)
            raise ValidationError(
                _(
                    'Please generate quality check for %s '
                    'inspection type %s'
                ) % (
                    self.picking_id.name,
                    type_label,
                )
            )

    def _validate_quality_checks(self, product, done_check_ids):
        """
        Validate quality check before submit/generate.
        """
        if self.quality_check_step == 0:
            raise ValidationError(
                _('Count must be greater than 0')
            )

        check_ids = self.picking_id.check_ids

        # ------------------------------------------------------------------
        # Existing checks for current product
        # ------------------------------------------------------------------
        existing_checks = check_ids.filtered(
            lambda check: (
                    # check.product_id == product and
                     check.id not in done_check_ids
            )
        )

        # ------------------------------------------------------------------
        # Pending checks
        # ------------------------------------------------------------------
        pending_checks = existing_checks.filtered(
            lambda check: (
                    check.quality_state == 'none'
                    and not check.not_applicable
            )
        )

        if pending_checks:
            raise ValidationError(
                _('First Finish Pending Inspection Tasks.')
            )

        # ------------------------------------------------------------------
        # Inspection stage validation
        # ------------------------------------------------------------------
        max_existing_stage = max(
            (
                self._stage_order.get(
                    check.point_id.inspection_type,
                    0,
                )
                for check in existing_checks
            ),
            default=0,
        )

        current_stage = self._stage_order.get(
            self.type,
            0,
        )

        if current_stage < max_existing_stage:
            raise ValidationError(
                _('Back Type Inspection Issue.')
            )

        # ------------------------------------------------------------------
        # Previous inspection validation
        # ------------------------------------------------------------------
        if self.type == 'visual':
            previous_checks = existing_checks.filtered(
                lambda check: (
                        check.point_id.inspection_type == 'mill_test'
                )
            )

            # Keep original logic:
            # Missing Mill Test is NOT checked here.
            if previous_checks.filtered(
                    lambda check: (
                            check.quality_state == 'none'
                            and not check.not_applicable
                    )
            ):
                raise ValidationError(
                    _('Finish Mill Test before generating Visual.')
                )

        elif self.type == 'detailed':
            previous_checks = existing_checks.filtered(
                lambda check: (
                        check.point_id.inspection_type == 'visual'
                )
            )

            if not previous_checks:
                raise ValidationError(
                    _('Visual must be generated first.')
                )

            if previous_checks.filtered(
                    lambda check: (
                            check.quality_state == 'none'
                            and not check.not_applicable
                    )
            ):
                raise ValidationError(
                    _('Finish Visual before generating Detailed.')
                )

        # ------------------------------------------------------------------
        # Inspection count validation
        # ------------------------------------------------------------------
        current_type_checks = existing_checks.filtered(
            lambda check: (
                    check.point_id.inspection_type == self.type
            )
        )

        # Original:
        # quality_check_step >= self.quality_check_step
        invalid_count_checks = current_type_checks.filtered(
            lambda check: (
                    check.quality_check_step >= self.quality_check_step
            )
        )

        if invalid_count_checks:
            raise ValidationError(
                _('Invalid Inspection Count.')
            )

        # Original not_allow2 logic
        if (
                not current_type_checks
                and self.quality_check_step != 1
        ):
            raise ValidationError(
                _('First inspection count must be 1')
            )

        # Original:
        # quality_check_step < self.quality_check_step
        previous_checks = current_type_checks.filtered(
            lambda check: (
                    check.quality_check_step < self.quality_check_step
            )
        )

        if previous_checks:
            # Original code:
            # sorted('quality_check_step', reverse=True)[0]
            #
            # We only need the highest step, so max() is enough.
            max_previous_step = max(
                previous_checks.mapped('quality_check_step')
            )

            if max_previous_step + 1 != self.quality_check_step:
                raise ValidationError(
                    _('Skipping Current Level.')
                )

    def _get_stage_checks(self, picking, inspection_type):
        """Return the generated checks of the picking for the given inspection type."""
        return picking.check_ids.filtered(
            lambda check: check.point_id.inspection_type == inspection_type
            and not check.point_id.is_view
        )

    def _get_moves_to_process(self):
        """Use explicitly selected moves, or all picking moves when none were selected."""
        self.ensure_one()
        if self.stock_move_ids:
            return self.stock_move_ids.filtered(
                lambda move: move.picking_id == self.picking_id
            )
        return self.picking_id.move_ids_without_package

    def _check_previous_stage_approval(self):
        """
        Checks can only be generated stage by stage, each stage must be approved
        on the picking before generating the checks of the next stage.
        """
        self.ensure_one()
        picking = self.picking_id
        if not picking.need_quality_check or picking.skip_quality_check:
            return

        if picking._qc_stage_approved('detailed'):
            raise ValidationError(
                _('Detail check of %s is already approved, no more quality check can be generated.')
                % picking.name
            )

        if self.type == 'visual' and self._get_stage_checks(picking, 'mill_test') and not picking._qc_stage_approved('mill_test'):
            raise ValidationError(
                _('Approve Mill Test QC check of %s before generating Visual quality checks.')
                % picking.name
            )

        if self.type == 'detailed' and self._get_stage_checks(picking, 'visual') and not picking._qc_stage_approved('visual'):
            raise ValidationError(
                _('Approve Visual check of %s before generating Detailed quality checks.')
                % picking.name
            )

    def action_submit(self):
        self.ensure_one()

        self.check_duplicate_and_generated_records()
        self._check_previous_stage_approval()

        # In the original action_submit(), done_checks is always empty.
        done_check_ids = set()

        for line in self._get_moves_to_process():
            if not self._get_quality_point(line.product_id,self.type,self.picking_id):
                continue

            self._validate_quality_checks(
                line.product_id,
                done_check_ids,
            )

        self.state = 'submitted'

    def action_approved(self):
        self.ensure_one()
        self.state = 'approved'

    def do_generate(self):
        self.ensure_one()

        self._check_previous_stage_approval()

        done_checks = self.env['quality.check']
        done_check_ids = set()

        inspection_type = self.type
        quality_check_step = self.quality_check_step

        for line in self._get_moves_to_process():
            if not self._get_quality_point(line.product_id,inspection_type,self.picking_id):
                continue

            self._validate_quality_checks(
                line.product_id,
                done_check_ids,
            )

            generated_checks = (
                line.with_context(
                    inspection_type=inspection_type,
                    quality_check_step=quality_check_step,
                )._create_custom_quality_checks()
            )

            done_checks |= generated_checks
            done_check_ids.update(generated_checks.ids)

        self.state = 'generated'

        return {
            'effect': {
                'fadeout': 'slow',
                'message': _('New Checks Generated'),
                'type': 'rainbow_man',
            }
        }

    # def check_duplicate_and_generated_records(self):
    #     qc_check_generate = self.env['quality.checks.generate']
    #     records = qc_check_generate.search(
    #         [
    #             ('id','!=',self.id),
    #             ('picking_id','=',self.picking_id.id),
    #             ('type','=', self.type),
    #             ('quality_check_step','=',self.quality_check_step),
    #         ]
    #     )
    #     if records:
    #         raise ValidationError('Duplicate Inspection Records.')
    #
    #     not_generated_records = qc_check_generate.search(
    #         [
    #             ('state','in', ('submitted','approved')),
    #             ('picking_id','=',self.picking_id.id),
    #         ]
    #     )
    #     if not_generated_records:
    #         raise ValidationError(
    #             _(
    #                 'Please generate quality check for %s inspection type %s'
    #             ) % (
    #                 self.picking_id.name,
    #                 self.type,
    #             )
    #         )
    #
    # def action_approved(self):
    #     self.state = 'approved'
    #
    # def action_submit(self):
    #     self.check_duplicate_and_generated_records()
    #     done_checks = self.env['quality.check']
    #     for line in self.picking_id.move_ids_without_package:
    #         qc_point = self.env['quality.point'].search([
    #             ('product_ids', 'in', [line.product_id.id]),
    #             ('inspection_type', '=', self.type),
    #             ('is_view', '=', False),
    #         ], limit=1)
    #         if not qc_point:
    #             continue
    #
    #         if self.quality_check_step == 0:
    #             raise ValidationError("Count must be greater than 0")
    #         pending = self.picking_id.check_ids.filtered(lambda
    #                                                          x: x.product_id == line.product_id and x.quality_state == 'none' and x.not_applicable == False and x.id not in done_checks.ids)
    #
    #         if pending:
    #             raise ValidationError('First Finish Pending Inspection Tasks.')
    #
    #         existing_checks = self.picking_id.check_ids.filtered(
    #             lambda x: x.product_id == line.product_id and x.id not in done_checks.ids
    #         )
    #         max_existing_stage = max(
    #             (self._stage_order.get(check.point_id.inspection_type, 0) for check in existing_checks),
    #             default=0,
    #         )
    #         current_stage = self._stage_order.get(self.type, 0)
    #         if current_stage < max_existing_stage:
    #             raise ValidationError('Back Type Inspection Issue.')
    #
    #         if self.type == 'visual':
    #             previous_checks = existing_checks.filtered(lambda x: x.point_id.inspection_type == 'mill_test')
    #             # if not previous_checks:  ## remove code for old record
    #             #     raise ValidationError('Mill Test must be generated first.')
    #             if previous_checks.filtered(lambda x: x.quality_state == 'none' and x.not_applicable == False):
    #                 raise ValidationError('Finish Mill Test before generating Visual.')
    #         elif self.type == 'detailed':
    #             previous_checks = existing_checks.filtered(lambda x: x.point_id.inspection_type == 'visual')
    #             if not previous_checks:
    #                 raise ValidationError('Visual must be generated first.')
    #             if previous_checks.filtered(lambda x: x.quality_state == 'none' and x.not_applicable == False):
    #                 raise ValidationError('Finish Visual before generating Detailed.')
    #
    #         not_allow = self.picking_id.check_ids.filtered(lambda
    #                                                            x: x.product_id == line.product_id and x.point_id.inspection_type == self.type and x.quality_check_step >= self.quality_check_step and x.id not in done_checks.ids).sorted(
    #             'quality_check_step', reverse=True)
    #         if not_allow:
    #             raise ValidationError('Invalid Inspection Count.')
    #
    #         not_allow = self.picking_id.check_ids.filtered(lambda
    #                                                            x: x.product_id == line.product_id and x.point_id.inspection_type == self.type and x.quality_check_step < self.quality_check_step and x.id not in done_checks.ids).sorted(
    #             'quality_check_step', reverse=True)
    #         not_allow2 = self.picking_id.check_ids.filtered(
    #             lambda x: x.product_id == line.product_id
    #                       and x.point_id.inspection_type == self.type
    #         )
    #         if not not_allow2 and self.quality_check_step != 1:
    #             raise ValidationError('First inspection count must be 1')
    #         if not_allow:
    #             not_allow = not_allow[0]
    #             if not_allow.quality_check_step + 1 != self.quality_check_step:
    #                 raise ValidationError('Skipping Current Level.')
    #     self.state = 'submitted'
    #

    #
    # def do_generate(self):
    #     done_checks = self.env['quality.check']
    #     for line in self.picking_id.move_ids_without_package:
    #         qc_point = self.env['quality.point'].search([
    #             ('product_ids', 'in', [line.product_id.id]),
    #             ('inspection_type', '=', self.type),
    #             ('is_view', '=', False),
    #         ], limit=1)
    #         if not qc_point:
    #             continue
    #
    #         if self.quality_check_step == 0:
    #             raise ValidationError("Count must be greater than 0")
    #         pending = self.picking_id.check_ids.filtered(lambda x: x.product_id == line.product_id and x.quality_state == 'none' and x.not_applicable == False and x.id not in done_checks.ids)
    #
    #         if pending:
    #             raise ValidationError('First Finish Pending Inspection Tasks.')
    #
    #         existing_checks = self.picking_id.check_ids.filtered(
    #             lambda x: x.product_id == line.product_id and x.id not in done_checks.ids
    #         )
    #         max_existing_stage = max(
    #             (self._stage_order.get(check.point_id.inspection_type, 0) for check in existing_checks),
    #             default=0,
    #         )
    #         current_stage = self._stage_order.get(self.type, 0)
    #         if current_stage < max_existing_stage:
    #             raise ValidationError('Back Type Inspection Issue.')
    #
    #         if self.type == 'visual':
    #             previous_checks = existing_checks.filtered(lambda x: x.point_id.inspection_type == 'mill_test')
    #             # if not previous_checks:  ## remove code for old record
    #             #     raise ValidationError('Mill Test must be generated first.')
    #             if previous_checks.filtered(lambda x: x.quality_state == 'none' and x.not_applicable == False):
    #                 raise ValidationError('Finish Mill Test before generating Visual.')
    #         elif self.type == 'detailed':
    #             previous_checks = existing_checks.filtered(lambda x: x.point_id.inspection_type == 'visual')
    #             if not previous_checks:
    #                 raise ValidationError('Visual must be generated first.')
    #             if previous_checks.filtered(lambda x: x.quality_state == 'none' and x.not_applicable == False):
    #                 raise ValidationError('Finish Visual before generating Detailed.')
    #
    #         not_allow = self.picking_id.check_ids.filtered(lambda x: x.product_id == line.product_id and x.point_id.inspection_type == self.type and x.quality_check_step >= self.quality_check_step and x.id not in done_checks.ids).sorted('quality_check_step', reverse=True)
    #         if not_allow:
    #             raise ValidationError('Invalid Inspection Count.')
    #
    #         not_allow = self.picking_id.check_ids.filtered(lambda x: x.product_id == line.product_id and x.point_id.inspection_type == self.type and x.quality_check_step < self.quality_check_step and x.id not in done_checks.ids).sorted('quality_check_step', reverse=True)
    #         not_allow2 = self.picking_id.check_ids.filtered(
    #             lambda x: x.product_id == line.product_id
    #                 and x.point_id.inspection_type == self.type
    #         )
    #         if not not_allow2 and self.quality_check_step != 1:
    #             raise ValidationError('First inspection count must be 1')
    #         if not_allow:
    #             not_allow = not_allow[0]
    #             if not_allow.quality_check_step+1 != self.quality_check_step:
    #                 raise ValidationError('Skipping Current Level.')
    #
    #         done_checks += line.with_context(inspection_type=self.type, quality_check_step=self.quality_check_step)._create_custom_quality_checks()
    #     self.state = 'generated'
    #     return {
    #         'effect': {
    #             'fadeout': 'slow',
    #             'message': _("New Checks Generated"),
    #             'type': 'rainbow_man',
    #         }
    #     }
