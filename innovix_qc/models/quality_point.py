from odoo import api, fields, models, _
from odoo.tools import html2plaintext


class QualityPoint(models.Model):
    _inherit = 'quality.point'

    sr_no = fields.Float('SR No.')
    aql_limit_level = fields.Boolean('AQL Limit & Level')
    operation_type = fields.Selection([('incoming', 'InBound'), ('outgoing', 'OutBound'), ('internal', 'Internal')], string="Type")
    inspection_type = fields.Selection(
        [('mill_test', 'Mill Test'), ('visual', 'Visual'), ('detailed', 'Detailed')],
        string="Inspection Type",
        required=True,
        default='visual',
    )
    is_view = fields.Boolean('View Type')

    def export_data(self, fields_to_export):
        result = super().export_data(fields_to_export)
        note_columns = [
            index for index, field_name in enumerate(fields_to_export)
            if field_name == 'note'
        ]
        if note_columns:
            for row in result.get('datas', []):
                for index in note_columns:
                    if index < len(row):
                        row[index] = html2plaintext(row[index] or '')
        return result

    @api.model
    def _get_domain(self, product_ids, picking_type_id, measure_on=False, on_demand=False):
        domain = super()._get_domain(product_ids=product_ids, picking_type_id=picking_type_id, measure_on=measure_on, on_demand=on_demand)
        if picking_type_id:
            if self._context.get('inspection_type'):
                # View points are real control points too: generate their checks
                # with the selected inspection stage, then _get_checks_values
                # marks those checks as passed automatically.
                domain += [('inspection_type', '=', self._context['inspection_type'])]
            else:
                if picking_type_id.code == 'incoming':
                    domain += [('inspection_type', '=', 'mill_test')]
                elif picking_type_id.code == 'outgoing':
                    domain += [('inspection_type', '=', 'detailed')]
        return domain

    def _get_checks_values(self, products, company_id, existing_checks=False):
        point_values = super()._get_checks_values(products=products, company_id=company_id, existing_checks=existing_checks)
        for point in point_values:
            if point.get('point_id'):
                point_id = self.env['quality.point'].browse(point['point_id'])
                if point_id.is_view:
                    point.update({
                        'quality_state': 'pass',
                    })
        return point_values
