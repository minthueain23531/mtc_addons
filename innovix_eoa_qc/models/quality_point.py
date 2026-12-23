from odoo import api, fields, models,_
from odoo.exceptions import UserError


class QualityPoint(models.Model):
    _inherit = 'quality.point'

    quality_check_step = fields.Integer(default=1)
    is_quality_check_step_generated = fields.Boolean(default=False, readonly=True)
    quality_point_line_ids = fields.One2many('quality.point.line', 'quality_point_id',readonly=False)

    def generate_quality_check_step(self):
        for rec in self:
            rec.quality_point_line_ids = [(0, 0, {'step': line+1}) for line in range(0, rec.quality_check_step)]
            rec.is_quality_check_step_generated =True


class QualityPointLine(models.Model):
    _name = 'quality.point.line'
    _inherit=['mail.thread','mail.activity.mixin']
    _description = 'Quality Point Line'

    quality_point_id = fields.Many2one('quality.point',readonly=True)
    responsible_id = fields.Many2one('res.users', tracking=True,readonly=True)
    step = fields.Integer(default=0, tracking=True,readonly=True)
    state = fields.Selection([('ok','OK'),('not_ok','Not OK')],readonly=True,tracking=True)
    checked = fields.Boolean(default=False, tracking=True,readonly=True)
    remark = fields.Text('Remark',tracking=True)

    def action_checked(self):
        for rec in self:
            rec.responsible_id = rec.env.user
            rec.checked = True

    def action_ok(self):
        for rec in self:
            if not rec.checked:
                raise UserError(_('Quality Point Line is not checked'))
            rec.state = 'ok'

    def action_not_ok(self):
        for rec in self:
            if not rec.checked:
                raise UserError(_('Quality Point Line is not checked'))
            rec.state = 'not_ok'
