from odoo import api, fields, models
from odoo.exceptions import UserError


class StockPickingType(models.Model):
    _inherit = 'stock.picking.type'

    is_return_type = fields.Boolean(string='Return Type')
    is_use_custom_seq = fields.Boolean(string='Use custom sequence', compute='_compute_is_use_custom_seq', store=True)

    @api.depends('sequence_id')
    def _compute_is_use_custom_seq(self):
        for rec in self:
            rec.is_use_custom_seq = True if rec.sequence_id and rec.sequence_id.code and 'custom.sequence' in rec.sequence_id.code else False

    # @api.onchange('sequence_id')
    # def _onchange_sequence_id(self):
    #     for rec in self:
    #         if rec.sequence_id and rec.sequence_id.code and 'custom.sequence' in rec.sequence_id.code:
    #             rec.sequence_code = rec.sequence_id.prefix.split('%')[0]
    #

    def _onchange_sequence_code(self):
        pass

    def write(self, vals):
        sequence_code = None
        if 'sequence_code' in vals:
            sequence_code = vals['sequence_code']
            del vals['sequence_code']
        for rec in self:
            if sequence_code:
                self.env.cr.execute("""
                            UPDATE stock_picking_type
                            SET sequence_code = %s
                            WHERE id = %s
                        """, (sequence_code, rec.id))
        res = super().write(vals)
        return res

    @api.onchange('code')
    def _onchange_code(self):
        code_dict = {'incoming': 'IN', 'outgoing': 'OUT', 'internal': 'INT', 'mrp_operation': 'MO', 'dropship': 'DR'}
        for rec in self:
            if rec.code:
                rec.sequence_id = None
                rec.sequence_code = code_dict[rec.code]

    def _get_or_create_company_sequence(self, xml_id, company):
        base_sequence = self.env.ref(xml_id, raise_if_not_found=False)
        if not base_sequence:
            return False
        target_company = company or self.env.company
        existing_seq = self.env['ir.sequence'].search([
            ('code', '=', base_sequence.code),
            ('company_id', '=', target_company.id)
        ], limit=1)

        if existing_seq:
            return existing_seq.id

        new_seq = base_sequence.copy({
            'name': f"{base_sequence.name} ({target_company.name})",
            'company_id': target_company.id,
        })
        return new_seq.id

    def _create_return_operation_type(self, rec, code, sequence, seq_code):
        res = self.create({
            'name': f"{rec.name} Return",
            'code': code,
            'sequence_id': sequence,
            'sequence_code': seq_code,
            'warehouse_id': rec.warehouse_id.id,
            'company_id': rec.company_id.id,
            'default_location_src_id': rec.default_location_dest_id.id,
            'default_location_dest_id': rec.default_location_src_id.id,
            'is_return_type': True
        })
        return res

    @api.model_create_multi
    def create(self, vals_list):
        res = super().create(vals_list)
        for rec in res:
            company = rec.company_id or self.env.company

            if rec.code == 'incoming' and not rec.is_return_type:
                grnr_seq_id = self._get_or_create_company_sequence(
                    'stock_custom_sequence.custom_sequence_grnr', company
                )
                grn_seq_id = self._get_or_create_company_sequence(
                    'stock_custom_sequence.custom_sequence_grn', company
                )
                return_picking = self._create_return_operation_type(rec, 'outgoing', grnr_seq_id, 'OUT')
                rec.write({
                    'sequence_id': grn_seq_id,
                    'return_picking_type_id': return_picking.id,
                })

            elif rec.code == 'outgoing' and not rec.is_return_type:
                dor_seq_id = self._get_or_create_company_sequence(
                    'stock_custom_sequence.custom_sequence_dor', company
                )
                do_seq_id = self._get_or_create_company_sequence(
                    'stock_custom_sequence.custom_sequence_do', company
                )
                return_picking = self._create_return_operation_type(rec, 'incoming', dor_seq_id, 'IN')
                rec.write({
                    'sequence_id': do_seq_id,
                    'return_picking_type_id': return_picking.id,
                })

            elif rec.code == 'mrp_operation' and not rec.is_return_type:
                mo_seq_id = self._get_or_create_company_sequence(
                    'stock_custom_sequence.custom_sequence_mo', company
                )
                rec.write({'sequence_id': mo_seq_id})

            elif rec.code == 'internal':
                int_seq_id = self._get_or_create_company_sequence(
                    'stock_custom_sequence.custom_sequence_int', company
                )
                rec.write({'sequence_id': int_seq_id})

        return res

    # @api.model_create_multi
    # def create(self, vals_list):
    #     res = super().create(vals_list)
    #     for rec in res:
    #         if rec['code'] == 'incoming' and rec['is_return_type'] == False:
    #             return_sequence = self.env.ref('stock_custom_sequence.custom_sequence_grnr').id
    #             return_picking = self._create_return_operation_type(rec, 'outgoing', return_sequence, 'OUT')
    #             rec.write({
    #                 'sequence_id': self.env.ref('stock_custom_sequence.custom_sequence_grn').id,
    #                 'return_picking_type_id': return_picking.id,
    #             })
    #         elif rec['code'] == 'outgoing' and rec['is_return_type'] == False:
    #             return_sequence = self.env.ref('stock_custom_sequence.custom_sequence_dor').id
    #             return_picking = self._create_return_operation_type(rec, 'incoming', return_sequence, 'IN')
    #             rec.write({
    #                 'sequence_id': self.env.ref('stock_custom_sequence.custom_sequence_do').id,
    #                 'return_picking_type_id': return_picking.id,
    #             })
    #         elif rec['code'] == 'mrp_operation' and rec['is_return_type'] == False:
    #             rec.write({
    #                 'sequence_id': self.env.ref('stock_custom_sequence.custom_sequence_mo').id,
    #             })
    #         elif rec['code'] == 'internal':
    #             rec.write({
    #                 'sequence_id': self.env.ref('stock_custom_sequence.custom_sequence_int').id,
    #             })
    #     return res