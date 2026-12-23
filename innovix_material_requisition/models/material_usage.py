from collections import defaultdict

from odoo import fields, models, api, _
from odoo.exceptions import ValidationError
from odoo.tools.float_utils import float_compare


class MaterialUsage(models.Model):
    _inherit = "material.usage"

    mr_id = fields.Many2one(
        "material.requisition",
        string="Material Requisition",
        domain="[('request_type_id.is_usage', '=', True), ('state', 'in',['approve_3', 'final_approve']), ('has_sufficient_qty', '=', True)]",
    )
    request_type_id = fields.Many2one(
        "mr.request.type",
        string="Request Type",
        related="mr_id.request_type_id",
        store=True,
        readonly=True,
    )
    order_type = fields.Many2one(
        "order.type",
        string="Order Type",
        related="mr_id.order_type",
        store=True,
        readonly=True,
    )
    department_id = fields.Many2one(
        "hr.department",
        string="Department",
        related="mr_id.department_id",
        store=True,
        readonly=True,
    )
    request_person_id = fields.Many2one(
        "res.users",
        string="Request Person",
        related="mr_id.create_uid",
        store=True,
        readonly=True,
    )

    def _get_mr_usage_totals(self, mr, exclude_usage_ids=()):
        lines = self.env['material.usage.line'].search([
            ('material_id.mr_id', '=', mr.id),
            ('material_id.state', '!=', 'cancel'),
            ('material_id', 'not in', list(exclude_usage_ids)),
            ('mr_line_id', '!=', False),
        ])
        totals = defaultdict(float)
        for line in lines:
            if line.mr_line_id.request_id != mr or line.product_id != line.mr_line_id.product_id:
                raise ValidationError(_('An existing usage line has an invalid MR line or product.'))
            totals[line.mr_line_id.id] += line.uom_id._compute_quantity(
                line.usage_qty, line.mr_line_id.product_uom, round=False,
            )
        return totals

    @api.onchange('mr_id')
    def onchange_mr_id(self):
        for usage in self:
            if not usage.mr_id:
                continue
            usage.location_id = usage.mr_id.location_dest_id
            usage.scheduled_date = usage.mr_id.schedule_date
            usage.branch_id = usage.mr_id.branch_id
            totals = usage._get_mr_usage_totals(usage.mr_id, usage._origin.ids)
            commands = [fields.Command.clear()]
            for mr_line in usage.mr_id.line_ids:
                remaining = mr_line.product_uom_qty - totals[mr_line.id]
                if not mr_line.product_id or not mr_line.product_uom or float_compare(
                    remaining, 0, precision_rounding=mr_line.product_uom.rounding,
                ) <= 0:
                    continue
                commands.append(fields.Command.create({
                    'mr_line_id': mr_line.id,
                    'product_id': mr_line.product_id.id,
                    'name': mr_line.product_id.name,
                    'remark': mr_line.remark,
                    'usage_qty': remaining,
                    'uom_id': mr_line.product_uom.id,
                }))
            usage.material_lines = commands

    def _validate_mr_usage_totals(self):
        mrs = self.filtered(lambda usage: usage.mr_id and usage.state != 'cancel').mapped('mr_id')
        if not mrs:
            return
        # Serialize simultaneous reservations on the same requisition.
        self.env.cr.execute('SELECT id FROM material_requisition WHERE id IN %s ORDER BY id FOR UPDATE', [tuple(mrs.ids)])
        for mr in mrs:
            totals = self._get_mr_usage_totals(mr)
            for mr_line in mr.line_ids:
                if mr_line.product_uom and float_compare(
                    totals[mr_line.id], mr_line.product_uom_qty,
                    precision_rounding=mr_line.product_uom.rounding,
                ) > 0:
                    raise ValidationError(_(
                        'Usage for %(product)s exceeds the requested quantity on MR line %(line)s.',
                        product=mr_line.product_id.display_name, line=mr_line.id,
                    ))

    @api.constrains('material_lines', 'mr_id', 'state')
    def _check_usage_not_exceed(self):
        self._validate_mr_usage_totals()

class MaterialUsageLine(models.Model):
    _inherit = 'material.usage.line'

    mr_line_id = fields.Many2one('material.requisition.items', string='MR Line', index=True, ondelete='restrict')
    @api.constrains('mr_line_id', 'product_id', 'uom_id', 'usage_qty', 'material_id')
    def _check_mr_line_and_quantity(self):
        for line in self:
            if line.material_id.mr_id and not line.mr_line_id:
                raise ValidationError(_('Select an MR line for each usage line.'))
        self.mapped('material_id')._validate_mr_usage_totals()
