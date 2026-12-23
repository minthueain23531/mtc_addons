from odoo import api, fields, models, _
from odoo.exceptions import ValidationError
import json


class QualityCheck(models.Model):
    _inherit = 'quality.check'
    # _order = "quality_check_step, id"
    _order = "product_id, id"

    quality_check_step = fields.Integer(string="Inspection Count", default=1)
    root_cause = fields.Char(string='Root Cause')
    issue_type = fields.Char(string='Issue Type')
    measure_no = fields.Char(string='Measure')
    number = fields.Char('Number')
    check_number = fields.Integer()
    inspection_type = fields.Selection(
        [('mill_test', 'Mill Test'), ('visual', 'Visual'), ('detailed', 'Detailed')],
        string="Inspection Type",
        related='point_id.inspection_type',
        store=True,
    )
    sr_no = fields.Float('SR No.', related='point_id.sr_no', store=True)
    product_categ_id = fields.Many2one(
        'product.category',
        string='Product Category',
        related='product_id.categ_id',
        store=True,
        readonly=True,
    )
    not_applicable = fields.Boolean(
        string='Not Applicable',
    )
    move_line_id = fields.Many2one(
        comodel_name='stock.move.line',
        string='Products',
        required=False)

    # @api.constrains('quality_check_step', 'picking_id', 'point_id', 'product_id')
    # def check_valid_checks(self):
    #     if len(self) == 1:
    #         if self.quality_check_step == 0:
    #             raise ValidationError("Count must be greater than 0")
    #         if self.picking_id and self.quality_check_step and self.point_id:
    #             pending = self.picking_id.check_ids.filtered(lambda x: x.product_id == self.product_id and x.quality_state == 'none' and x.id != self.id)
    #             type = self.point_id.inspection_type
    #             if pending:
    #                 raise ValidationError('First Finish Pending Inspection Tasks.')
    #             if type == 'visual':
    #                 not_allow = self.picking_id.check_ids.filtered(lambda x: x.product_id == self.product_id and x.point_id.inspection_type == 'detailed' and x.id != self.id)
    #                 if not_allow:
    #                     raise ValidationError('Back Type Inspection Issue.')
    #             not_allow = self.picking_id.check_ids.filtered(lambda x: x.product_id == self.product_id and x.point_id.inspection_type == type and x.quality_check_step > self.quality_check_step and x.id != self.id)
    #             if not_allow:
    #                 raise ValidationError('Invalid Inspection Count.')
    #
    #             not_allow = self.picking_id.check_ids.filtered(lambda x: x.product_id == self.product_id and x.point_id.inspection_type == type and x.quality_check_step < self.quality_check_step and x.id != self.id).sorted('quality_check_step', reverse=True)
    #
    #             if not_allow:
    #                 not_allow = not_allow[0]
    #                 if not_allow.quality_check_step+1 != self.quality_check_step:
    #                     raise ValidationError('Skipping Current Level.')

    def _get_check_action_name(self):
        self.ensure_one()
        num_map = {
            1: "First",
            2: "Second",
            3: "Third",
            4: "Fourth",
            5: "Five",
            6: "Six",
            7: "Seven",
        }
        label_map = {
            'mill_test': 'Mill Test',
            'visual': 'Visual',
            'detailed': 'Detailed',
        }
        action_name = super()._get_check_action_name()
        if self.point_id.inspection_type and self.quality_check_step <= 7:
            inspection_label = label_map.get(self.point_id.inspection_type, self.point_id.inspection_type.capitalize())
            action_name += "(" + inspection_label + ")" + "[" + num_map.get(self.quality_check_step) + " Inspection]" if self.quality_check_step else ""
        return action_name


    def print_quality_report_template(self):
        # datas = json.loads(self._context.get('datas'))
        datas = self._context.get('datas')
        return self.env.ref('innovix_qc.report_quality_print_pdf').report_action(
            self, data={'datas': datas or []})

    def generate_quality_checks(self, val):
        try:
            fail_msg = {'success': False, 'msg': 'Invalid Datas'}
            pass_msg = {'success': True, 'msg': 'Successfully Create Quality Checks'}
            if not val:
                return fail_msg
            product_id = val.get('product_id')
            res_model = val.get('res_model')
            res_id = val.get('res_id')
            standard = val.get('standard')
            current = val.get('current')
            if not product_id or not res_id or not res_id or not res_model or not standard or not current:
                return fail_msg
            if current > standard:
                return fail_msg.update({'msg': 'Invalid Current Step'})

            while current < standard:
                domain = [('product_id', '=', int(product_id)), ('quality_check_step', '=', current)]
                if res_model == 'stock.picking':
                    domain += [('picking_id', '=', int(res_id))]
                elif res_model == 'mrp.production':
                    domain += [('production_id', '=', int(res_id))]
                checks = self.env['quality.check'].search(domain, order='id asc')
                if checks:
                    checks.copy()
                current += 1
            return pass_msg
        except Exception as e:
            return {"success": False, "message": str(e)}

    def action_open_quality_check_wizard(self, current_check_id = None):
        checks = self.filtered(lambda c: not c.not_applicable)
        if not checks:
            return False
        return super(QualityCheck, checks).action_open_quality_check_wizard()

    # @api.onchange('quality_check_step')
    # def constrains_quality_check_step(self):
    #     if self.quality_check_step == 0:
    #         raise ValidationError('Invalid Quality Check Step')
    #     if self.product_id and self.quality_check_step > self.product_id.quality_check_step:
    #         raise ValidationError('Modify Check Step must not be greater than Standard Step Count.')
    #
    # def copy(self, default=None):
    #     default = dict(default or {})
    #     new_checks = super().copy(default)
    #     if new_checks:
    #         for check in new_checks:
    #             if check.product_id and check.product_id.quality_check_step < check.quality_check_step+1:
    #                 raise ValidationError('Modify Check Step must not be greater than Standard Step Count.')
    #             check.quality_check_step += 1
    #     return new_checks


class QualityAlertTeam(models.Model):
    _inherit = "quality.alert.team"

    inbound_check_count = fields.Integer('# Quality Checks', compute='_compute_inbound_check_count')
    outbound_check_count = fields.Integer('# Quality Checks', compute='_compute_outbound_check_count')
    manual_check_count = fields.Integer('# Quality Checks', compute='_compute_manual_check_count')
    inbound_pending = fields.Integer('# Quality Checks', compute='_compute_inbound_pending_count')
    outbound_pending = fields.Integer('# Quality Checks', compute='_compute_outbound_pending_count')

    def quality_check_action_team_inbound(self):
        self.ensure_one()
        domain = ['|', ('picking_id.picking_type_id.code', '=', 'incoming'), ('production_id', '!=', None), ('quality_check_step', '=', 1), ('team_id', 'in', self.ids), ('quality_state', '=', 'none')]
        action = {
            'name': _('Quality Checks'),
            'type': 'ir.actions.act_window',
            'res_model': 'quality.check',
            'view_type': 'list',
            'view_mode': 'list,form',
            'domain': domain,
        }
        return action

    def quality_check_action_team_outbound(self):
        self.ensure_one()
        domain = [('quality_check_step', '=', 1), ('picking_id', '!=', 'none'), ('picking_id.picking_type_id.code', '=', 'outgoing'), ('team_id', 'in', self.ids), ('quality_state', '=', 'none')]
        action = {
            'name': _('Quality Checks'),
            'type': 'ir.actions.act_window',
            'res_model': 'quality.check',
            'view_type': 'list',
            'view_mode': 'list,form',
            'domain': domain,
        }
        return action

    def quality_check_action_team_manual(self):
        self.ensure_one()
        domain = [('quality_check_step', '>', 1), ('team_id', 'in', self.ids), ('quality_state', '=', 'none')]
        action = {
            'name': _('Quality Checks'),
            'type': 'ir.actions.act_window',
            'res_model': 'quality.check',
            'view_type': 'list',
            'view_mode': 'list,form',
            'domain': domain,
        }
        return action

    def _compute_inbound_check_count(self):
        check_data = self.env['quality.check']._read_group(['|', ('picking_id.picking_type_id.code', '=', 'incoming'), ('production_id', '!=', None), ('quality_check_step', '=', 1), ('team_id', 'in', self.ids), ('quality_state', '=', 'none')], ['team_id'], ['__count'])
        check_result = {team.id: count for team, count in check_data}
        for team in self:
            team.inbound_check_count = check_result.get(team.id, 0)

    def _compute_outbound_check_count(self):
        check_data = self.env['quality.check']._read_group([('quality_check_step', '=', 1), ('picking_id', '!=', 'none'), ('picking_id.picking_type_id.code', '=', 'outgoing'), ('team_id', 'in', self.ids), ('quality_state', '=', 'none')], ['team_id'], ['__count'])
        check_result = {team.id: count for team, count in check_data}
        for team in self:
            team.outbound_check_count = check_result.get(team.id, 0)

    def _compute_manual_check_count(self):
        check_data = self.env['quality.check']._read_group([('quality_check_step', '>', 1), ('team_id', 'in', self.ids), ('quality_state', '=', 'none')], ['team_id'], ['__count'])
        check_result = {team.id: count for team, count in check_data}
        for team in self:
            team.manual_check_count = check_result.get(team.id, 0)

    def _compute_inbound_pending_count(self):
        for rec in self:
            rec.inbound_pending = len(rec.get_pending_quality_list('incoming'))

    def _compute_outbound_pending_count(self):
        for rec in self:
            rec.outbound_pending = len(rec.get_pending_quality_list('outgoing'))
    def update_pending_quality_list(self, vals):
        if vals:
            for val in vals:
                product_id = self.env['product.product'].browse(val.get('product_id'))
                check = {
                    'product': product_id.name,
                    'function': '',
                    'standard': product_id.quality_check_step,
                    'current': val['step'],
                }

                if val['res_id']:
                    if val['res_model'] == 'stock.picking':
                        picking_id = self.env[val['res_model']].browse(val.get('res_id'))
                        check.update({'function': 'Delivery' if picking_id.picking_type_id.code == 'outgoing' else 'Receipt'})
                    elif val['res_model'] == 'mrp.production':
                        mrp_id = self.env[val['res_model']].browse(val.get('res_id'))
                        check.update({'function': 'Manufacturing'})
                val.update(check)
        return vals
    def get_pending_quality_list(self, type):
        vals = []
        where_clause = ""
        if type == 'incoming':
            where_clause = " AND pick_type.code = 'incoming' "
        if type == 'outgoing':
            where_clause = " AND pick_type.code = 'outgoing' "
        # SQL Query
        pick_query = """
            SELECT 
                MAX(qc.id) AS id,
                qc.product_id,
                qc.picking_id AS res_id,
                MAX(qc.quality_check_step) AS step,
                'stock.picking' AS res_model,
				pick.name as name
            FROM quality_check qc
            JOIN product_product pp ON pp.id = qc.product_id
            JOIN product_template pt on pt.id=pp.product_tmpl_id
			JOIN stock_picking pick on pick.id=qc.picking_id
			JOIN stock_picking_type pick_type on pick_type.id=pick.picking_type_id
            WHERE qc.picking_id IS NOT NULL
            """ + where_clause + """
            GROUP BY qc.product_id, qc.picking_id, pt.quality_check_step, pick.name
            HAVING MAX(qc.quality_check_step) < pt.quality_check_step;
        """
        self.env.cr.execute(pick_query)
        pick_records = self.env.cr.dictfetchall()
        vals += self.update_pending_quality_list(pick_records)
        if type == 'incoming':
            mrp_query = """
                SELECT 
                    MAX(qc.id) AS id,
                    qc.product_id,
                    qc.production_id AS res_id,
                    MAX(qc.quality_check_step) AS step,
                    'mrp.production' AS res_model,
                    mrp.name as name
                FROM quality_check qc
                JOIN product_product pp ON pp.id = qc.product_id
                JOIN product_template pt on pt.id=pp.product_tmpl_id
                JOIN mrp_production mrp on mrp.id=qc.production_id
                WHERE qc.production_id IS NOT NULL
                GROUP BY qc.product_id, qc.production_id, pt.quality_check_step, mrp.name
                HAVING MAX(qc.quality_check_step) < pt.quality_check_step;
            """
            self.env.cr.execute(mrp_query)
            mrp_records = self.env.cr.dictfetchall()
            vals += self.update_pending_quality_list(mrp_records)
        return vals

    def remain_process_inbound_list(self):
        return {
            "name": "List View",
            "type": "ir.actions.client",
            "tag": "innovix_qc.QualityStatus",
            "target": "current",
            "context": {
                'datas': self.get_pending_quality_list('incoming'),
            }
        }

    def remain_process_outbound_list(self):
        return {
            "name": "List View",
            "type": "ir.actions.client",
            "tag": "innovix_qc.QualityStatus",
            "target": "current",
            "context": {
                'datas': self.get_pending_quality_list('outgoing'),
            }
        }
