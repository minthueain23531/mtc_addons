from odoo import api, fields, models
from odoo.tools import html2plaintext
from odoo.exceptions import AccessError, ValidationError

# Simple mapping for first few numbers
ordinal_map = {
    1: 'First',
    2: 'Second',
    3: 'Third',
    4: 'Fourth',
    5: 'Fifth',
    6: 'Sixth',
    7: 'Seventh',
    8: 'Eighth',
    9: 'Ninth',
    10: 'Tenth'
}


def update_check_sr(records):
    for record in records:
        parent_sr = record.get('sr')
        checks = record.get('checks', [])

        if not checks:
            continue

        # If parent sr is like 1.0 → treat as integer
        is_integer_sr = float(parent_sr).is_integer()

        for idx, check in enumerate(checks, start=1):
            if is_integer_sr and len(checks) == 1:
                check['sr'] = int(parent_sr)
            else:
                check['sr'] = f"{parent_sr}.{idx}"

    return records


# def next_version(current_version):
#     """
#     current_version: str like '1.1' or '1.1.3'
#     returns next version by incrementing the last number
#     """
#     parts = current_version.split(".")
#     parts[-1] = str(int(parts[-1]) + 1)  # increment last number
#     return ".".join(parts)


class QualityPrintControl(models.TransientModel):
    _name = 'quality.print.control'
    _description = "Quality Print Control"

    name = fields.Char('Description')
    product_id = fields.Many2one('product.product', string="Product", required=True)
    product_lot_id = fields.Many2one(
        'stock.move.line',
        string='Product with Lots',
    )
    is_lot_product = fields.Boolean(
        compute='_compute_is_lot_product',
    )
    res_id = fields.Integer('Res ID')
    res_model = fields.Char('Res Model')
    product_ids = fields.Many2many('product.product', string='Filter Products')
    inspection_type = fields.Selection(
        [('mill_test', 'Mill Test'), ('visual', 'Visual'), ('detailed', 'Detailed')],
        string="Inspection Type",
        required=True,
    )

    _approval_method_by_type = {
        'mill_test': 'action_mill_test_qc_approve',
        'visual': 'action_visual_qc_approve',
        'detailed': 'action_detail_qc_approve',
    }
    _approval_slot_by_level = {
        1: 'prepared_by',
        2: 'checked_by',
        3: 'approved_by',
    }

    @api.depends('product_id', 'product_id.tracking')
    def _compute_is_lot_product(self):
        for wizard in self:
            wizard.is_lot_product = wizard.product_id.tracking == 'lot'

    @api.onchange('product_id')
    def _onchange_product_id(self):
        self.product_lot_id = False

    def _check_product_lot(self):
        self.ensure_one()
        if (
            self.res_model == 'stock.picking'
            and self.inspection_type == 'detailed'
            and self.is_lot_product
            and not self.product_lot_id
        ):
            raise ValidationError('Please select a product lot.')
        if self.product_lot_id and (
            self.product_lot_id.product_id != self.product_id
            or self.product_lot_id.picking_id.id != self.res_id
        ):
            raise ValidationError('The selected lot does not belong to this product and picking.')

    def _get_product_quality_checks(self):
        """Get this product's checks, narrowed to the chosen lot for detail prints."""
        self.ensure_one()
        domain = self.get_default_domain() + [
            ('inspection_type', '=', self.inspection_type),
            ('product_id', '=', self.product_id.id),
        ]
        if self.inspection_type in ('mill_test', 'visual'):
            domain.append(('quality_check_step', '=', 1))
        if self.inspection_type == 'detailed' and self.product_lot_id:
            domain.append(('move_line_id', 'in', self._get_selected_lot_move_lines().ids))
        return self.env['quality.check'].search(domain)

    def _get_selected_lot_move_lines(self):
        """Return every picking move line for the selected product lot."""
        self.ensure_one()
        if not self.product_lot_id:
            return self.env['stock.move.line']
        lot_name = self.product_lot_id.lot_id.name or self.product_lot_id.lot_name
        return self.get_picking().move_line_ids.filtered(
            lambda line: line.product_id == self.product_id
            and (line.lot_id.name or line.lot_name) == lot_name
        )

    def _get_product_qc_item_checks(self, picking):
        checks = picking.get_qc_item_checks(
            self.product_id,
            inspection_type=self.inspection_type,
        )
        if self.inspection_type == 'detailed' and self.product_lot_id:
            lot_move_lines = self._get_selected_lot_move_lines()
            checks = checks.filtered(
                lambda line: line.move_line_id in lot_move_lines
            )
        return checks

    @api.constrains('inspection_type')
    def check_check_ids(self):
        picking_id = self.get_picking()
        if not picking_id.check_ids:
            raise ValidationError('Nothing to Show')

    # Additional Fields
    # date = fields.Date('Date')
    # total_qty = fields.Float('Total Qty')
    # inspection_qty = fields.Float('Inspection Qty')
    # received_date = fields.Date("Received Date")
    # commodity_name = fields.Char('Commodity')
    # mill_name = fields.Char('Mill')
    # pack_qty = fields.Float('Pack Qty')
    # ref_no = fields.Char('Ref No.')
    # eta = fields.Char('ETA')
    # actual_take_out_date = fields.Date('Actual Take Out Date')
    # inspection_time = fields.Char('Inspection Time & Humidity %')
    # pick_no = fields.Char('Pick No.')
    # partner_name = fields.Char('Partner')
    # country_origin = fields.Char("Country Of Origin")
    # pr_no = fields.Char('PR No.')
    # vessel = fields.Char('Vessel')
    # port_of_discharge = fields.Char('Port Of Discharge')
    # trick_no = fields.Char('Trick No.')
    # aql_limit_level = fields.Char('AQL Limit & Level', compute='compute_aql_limit_level')
    # desc = fields.Char('Description')
    # print_type = fields.Char('Print Type')

    # @api.onchange('product_id')
    # def onchange_product_id(self):
    #     if self.res_model == 'stock.picking':
    #         picking_id = self.env['stock.picking'].browse(self.res_id)
    #         line_ids = picking_id.move_ids_without_package.filtered(lambda x: x.product_id == self.product_id)
    #         if line_ids:
    #             line_id = line_ids[0]
    #             self.total_qty = line_id.product_uom_qty
    #             self.inspection_qty = line_id.tc_qty
    #             self.pack_qty = line_id.tc_qty
    #             self.pick_no = picking_id.name
    #
    # @api.onchange('res_id', 'res_model')
    # def compute_aql_limit_level(self):
    #     for rec in self:
    #         result = ''
    #         domain = [('point_id.aql_limit_level', '=', True)] + self.get_default_domain()
    #         aql_ids = self.env['quality.check'].search(domain)
    #         for aql in aql_ids:
    #             if aql.additional_note:
    #                 result += aql.additional_note
    #         rec.aql_limit_level = result

    @api.model
    def default_get(self, fields_list):
        res = super().default_get(fields_list)
        if self._context.get('active_id'):
            res['res_id'] = self._context.get('active_id')
        if self._context.get('active_model'):
            res['res_model'] = self._context.get('active_model')
        return res

    def get_default_domain(self):
        domain = []
        if self.res_model == 'mrp.production':
            domain += [('production_id', '=', self.res_id)]
        elif self.res_model == 'stock.picking':
            domain += [('picking_id', '=', self.res_id)]
        return domain

    # def get_check_2_value(self):
    #     vals = []
    #     # domain = [('quality_check_step', '<=', 1)]
    #     domain = [('point_id.aql_limit_level', '=', False), ('product_id', '=', self.product_id.id)] + self.get_default_domain()
    #     # domain = [('point_id.aql_limit_level', '=', False)] + self.get_default_domain()
    #     check_2_ids = self.env['quality.check'].search(domain)
    #     count_1_ids = check_2_ids.filtered(lambda x: x.quality_check_step == 1)
    #     titles = [i.title for i in count_1_ids]
    #     titles = list(dict.fromkeys(titles))
    #
    #     counts = [i.quality_check_step for i in check_2_ids]
    #     counts = list(dict.fromkeys(counts))
    #     counts = sorted(counts)
    #
    #     ordinals = [ordinal_map.get(n, str(n)) for n in counts]
    #     start = 1.0  # starting prefix
    #
    #     main_index = 1
    #
    #     for title in titles:
    #         # First-level serial: 1.1, 1.2, ...
    #         item_sr = f"{int(start)}.{main_index}"
    #         inner_value_ids = count_1_ids.filtered(lambda x: x.point_id.title == title)
    #         all_value_ids = check_2_ids.filtered(lambda x: x.point_id.title == title)
    #         if inner_value_ids:
    #             current_version = inner_value_ids[0].point_id.sr_no
    #             title_version = current_version
    #             val = {
    #                 'title': title,
    #                 'lines': [],
    #                 'title_version': item_sr,
    #             }
    #             # Process second-level lines
    #             line_index = 1
    #             for i in inner_value_ids:
    #                 # e.g. 1.1.1, 1.1.2
    #                 line_sr = f"{item_sr}.{line_index}"
    #                 # current_version = next_version(current_version)
    #                 current_version = 1
    #                 line = {
    #                     'id': i.id,
    #                     'note': html2plaintext(i.note or ""),
    #                     'additional_note': i.additional_note,
    #                     'state': 'pass',
    #                     'current_version': line_sr,
    #                 }
    #                 line_index += 1
    #                 for count in counts:
    #                     count_id = all_value_ids.filtered(lambda x: x.quality_check_step == count and x.note == i.note)
    #                     if count_id:
    #                         count_id = count_id[0]
    #                         line.update({count: count_id.quality_state})
    #                 val['lines'].append(line)
    #             main_index += 1
    #             vals.append(val)
    #     return vals, counts, ordinals

    # def get_check_1_title(self):
    #     title = {
    #         0: ['Date', 'Inspection Time & Humidity %'],
    #         1: ['Total Qty', 'Sale Order No'],
    #         2: ['Inspection Qty', 'GRN Number'],
    #         3: ['Received Date', 'Supplier Name'],
    #         4: ['Commodity Name', 'Country of Origin'],
    #         5: ['Mill Nam', 'PR Number'],
    #         6: ['Packing List QTY', 'Vessel Name'],
    #         7: ['PO Number', 'Port of discharge'],
    #         8: ['ETA (Estimated Time Arrival)', 'Tracking No'],
    #         9: ['Actual Take Out Date', 'AQL Limit & Level'],
    #     }
    #     return title

    # def get_check_1_value(self):
    #     vals = self.prepare_additional_vals()
    #     return {
    #         'Date': vals.get('date'), 'Inspection Time & Humidity %': vals.get('inspection_time'), 'Total Qty': vals.get('total_qty'), 'Sale Order No': vals.get('ref_no'), 'Inspection Qty': vals.get('inspection_qty'), 'GRN Number': vals.get('pick_no'),
    #         'Received Date': vals.get('received_date'), 'Supplier Name': vals.get('partner_name'), 'Commodity Name': vals.get('commodity_name'), 'Country of Origin': vals.get('country_origin'), 'Mill Name': vals.get('mill_name'), 'PR Number': vals.get('pr_no'), 'Packing List QTY': vals.get('pack_qty'),
    #         'Vessel Name': vals.get('vessel'), 'PO Number': vals.get('ref_no'), 'Port of discharge': vals.get('port_of_discharge'), 'ETA (Estimated Time Arrival)': vals.get('eta'), 'Tracking No': vals.get('trick_no'), 'Actual Take Out Date': vals.get('actual_take_out_date'), 'AQL Limit & Level': vals.get('aql_limit_level'),
    #         'desc': self.desc,
    #     }

    # def prepare_additional_vals(self):
    #     return {
    #         'date': self.date,
    #         'total_qty': self.total_qty,
    #         'inspection_qty': self.inspection_qty,
    #         'received_date': self.received_date,
    #         'commodity_name': self.commodity_name,
    #         'mill_name': self.mill_name,
    #         'pack_qty': self.pack_qty,
    #         'ref_no': self.ref_no,
    #         'eta': self.eta,
    #         'actual_take_out_date': self.actual_take_out_date,
    #         'inspection_time': self.inspection_time,
    #         'pick_no': self.pick_no,
    #         'partner_name': self.partner_name,
    #         'country_origin': self.country_origin,
    #         'pr_no': self.pr_no,
    #         'vessel': self.vessel,
    #         'port_of_discharge': self.port_of_discharge,
    #         'trick_no': self.trick_no,
    #         'aql_limit_level': self.aql_limit_level,
    #     }
    #
    # def get_checks_result(self, records, steps):
    #     pass_res = fail_res = not_applicable = 0
    #     if records and steps:
    #         for rec in records:
    #             if rec.get('lines'):
    #                 for line in rec['lines']:
    #                     for step in steps:
    #                         if line.get(step) == 'none':
    #                             not_applicable += 1
    #                         elif line[step] == 'pass':
    #                             pass_res += 1
    #                         else:
    #                             fail_res += 1
    #     total_check = pass_res + fail_res + not_applicable
    #     pass_per = (pass_res/total_check)*100 if total_check > 0 else 0
    #     fail_per = (fail_res/total_check)*100 if total_check > 0 else 0
    #     not_applicable_per = (not_applicable/total_check)*100 if total_check > 0 else 0
    #     is_pass = pass_per > 40
    #     return [
    #         {'id': 1, 'title': 'Yes', 'col1': pass_res, 'col2': pass_per},
    #         {'id': 2, 'title': 'No', 'col1': fail_res, 'col2': fail_per},
    #         {'id': 3, 'title': 'Not Applicable', 'col1': not_applicable, 'col2': not_applicable_per},
    #         {'id': 4, 'title': 'Total Checked', 'col1': pass_res + fail_res + not_applicable, 'col2': 0},
    #         {'id': 5, 'title': 'Result', 'col1': is_pass, 'col2': False if is_pass else True},
    #     ]

    def do_print(self):
        self._check_product_lot()
        # check_2, check_counts, ordinals = self.get_check_2_value()
        print_category = self.env['print.product.category'].search([('category_ids', 'in', self.product_id.categ_id.id)], limit=1)
        return {
            "name": f"{self.product_id.name} Quality Check",
            "type": "ir.actions.client",
            "tag": "innovix_qc.QualityPrint",
            "target": "current",
            "context": {
                'product': self.product_id.name,
                'product_with_lot': self.get_product_with_lot_name(),
                'has_product_lot': bool(self.inspection_type == 'detailed' and self.product_lot_id),
                'print_description': self.get_print_description(),
                'approval_signatures': self.get_approval_signatures(),
                'print_category': print_category.name if print_category else '',
                'inspect_type': self.inspection_type,
                'checks_1': self.prepare_checks_1(),
                'check_items': self.get_picking_checks_vals(),
                'issue_types': self.env['qc.issue.type'].get_issue_types(),
                # 'check_1_title': self.get_check_1_title(),
                # 'check_1_value': self.get_check_1_value(),
                # 'check_2_value': check_2,
                # 'check_counts': check_counts,
                # 'ordinals': ordinals,
                # 'check_totals': self.get_checks_result(check_2, check_counts),
                # 'print_type': self.print_type,
            }
        }

    def get_approval_signatures(self):
        """Read approved QC signatures, even when later checks changed the picking."""
        self.ensure_one()
        approval_values = {
            slot: {'name': '', 'signature': ''}
            for slot in self._approval_slot_by_level.values()
        }
        picking = self.get_picking()
        if len(picking) != 1:
            return approval_values

        try:
            panel = self.env['dam.rule'].get_panel('stock.picking', picking.id)
        except AccessError:
            return approval_values

        method_name = self._approval_method_by_type.get(self.inspection_type)
        approval = next((item for item in panel if item.get('key') == method_name), None)
        if not approval or approval.get('state') in ('reset', 'superseded'):
            return approval_values

        # A changed document stamp does not erase the signatures in this
        # method's approval history. Populate each slot only from its exact
        # approved level; never copy a lower level into higher slots.
        for step in approval.get('steps', []):
            slot = self._approval_slot_by_level.get(step.get('level'))
            if slot and step.get('state') == 'approved' and step.get('signature'):
                approval_values[slot] = {
                    'name': step.get('by') or '',
                    'signature': step['signature'],
                }
        return approval_values

    def get_picking_checks_vals(self):
        picking_id = self.get_picking()
        picking_checks = self._get_product_qc_item_checks(picking_id)
        vals = []
        if picking_checks:
            for check in picking_checks:
                vals.append({
                    'product': check.move_line_id.product_id.name,
                    'inspect_qty': check.inspect_qty,
                    'uom': check.move_line_id.product_uom_id.name,
                    'defect_qty_per': check.defect_qty_per,
                    'defect_type': check.defect_type,
                    'remark': check.remark,
                    'lot_name': check.move_line_id.lot_name,
                    'id': check.id,
                })
        return vals

    def get_picking(self):
        picking_id = self.env['stock.picking']
        if self._context.get('active_model') == 'stock.picking':
            picking_id = self.env['stock.picking'].browse(self._context.get('active_ids', []))
        return picking_id

    def get_pack_lines(self):
        picking_id = self.get_picking()
        return picking_id.packing_lists_id.packing_lists_line_ids.filtered(lambda x: x.product_id == self.product_id)

    def get_product_with_lot_name(self):
        self.ensure_one()
        product_name = self.product_id.display_name
        if self.inspection_type == 'detailed' and self.product_lot_id:
            lot_name = self.product_lot_id.lot_id.name or self.product_lot_id.lot_name
            if lot_name:
                return f'{product_name} [{lot_name}]'
        return product_name

    def get_print_description(self):
        self.ensure_one()
        description = ''
        if self.inspection_type == 'detailed':
            description = f'{description} - {self.get_product_with_lot_name()}'
        return description

    def get_pack_qty(self):
        pack_lines = self.get_pack_lines()
        uom_id = self.product_id.uom_id
        qty = 0.0
        for line in pack_lines:
            if not line.uom_id:
                continue
            if not uom_id:
                uom_id = line.uom_id
            line_qty = line.packing_qty
            if self.inspection_type == 'detailed' and self.product_lot_id:
                lot_name = self.product_lot_id.lot_id.name or self.product_lot_id.lot_name
                lot_lines = line.lot_line.filtered(
                    lambda lot_line: (lot_line.quant_id.lot_id.name or lot_line.lot) == lot_name
                )
                line_qty = sum(lot_lines.mapped('quantity'))
            qty += line.uom_id._compute_quantity(line_qty, uom_id, rounding_method='HALF-UP')
        return str(qty) + (' ' + uom_id.name if uom_id else '')

    def get_pick_qty(self):
        if self.inspection_type == 'detailed' and self.product_lot_id:
            uom_id = self.product_id.uom_id
            qty = 0.0
            for move_line in self._get_selected_lot_move_lines():
                line_uom = move_line.product_uom_id or uom_id
                if not uom_id:
                    uom_id = line_uom
                qty += line_uom._compute_quantity(
                    move_line.quantity,
                    uom_id,
                    rounding_method='HALF-UP',
                ) if line_uom and uom_id else move_line.quantity
            return str(qty) + (' ' + uom_id.name if uom_id else '')
        moves = self.get_moves()
        uom_id = self.product_id.uom_id
        qty = 0.0
        for line in moves:
            if not line.product_uom:
                continue
            if not uom_id:
                uom_id = line.product_uom
            qty += line.product_uom._compute_quantity(line.quantity, uom_id, rounding_method='HALF-UP')
        return str(qty) + (' ' + uom_id.name if uom_id else '')

    def get_moves(self):
        picking_id = self.get_picking()
        moves = picking_id.move_ids_without_package.filtered(lambda x: x.product_id == self.product_id)
        return moves

    def get_car_no(self):
        picking_id = self.get_picking()
        moves = self.get_moves().filtered(lambda x: x.car_no)
        if moves:
            return moves[0].car_no
        else:
            return ''


    def prepare_checks_1_titles(self, vals):
        if self.inspection_type == 'detailed':
            if vals.get('print_type') == 'InBound':
                return {
                    0: ['Date', 'Inspection Time & Humidity %'],
                    1: ['Total Qty', 'Sale Order No'],
                    2: ['Product with Lots'],
                    3: ['Inspection Qty', 'GRN Number'],
                    4: ['Received Date', 'Supplier Name'],
                    5: ['Commodity Name', 'Country of Origin'],
                    6: ['Mill Name', 'PR Number'],
                    7: ['Packing List QTY', 'Vessel Name'],
                    8: ['PO Number', 'Port of discharge'],
                    9: ['ETA (Estimated Time Arrival)', 'Tracking No'],
                    10: ['Actual Take Out Date', 'AQL Limit & Level'],
                }
            else:
                return {
                    0: ['Date', 'Inspection Time & Humidity %'],
                    1: ['Total Qty', 'Sale Order No'],
                    2: ['Product with Lots'],
                    3: ['Inspection Qty', 'Customer Name'],
                    4: ['Received Date', 'Car Number'],
                    5: ['Commodity Name', 'Country of Origin (Product)'],
                    6: ['Mill Name (Product)', 'DO Number'],
                    7: ['Packing List QTY', 'Vessel Name'],
                    8: ['PO Number', 'Loading Line'],
                    9: ['AQL Level', 'AQL Limit'],
                }
        elif self.inspection_type == 'visual':
            return {
                    0: ['Commodity', 'Inbound Date'],
                    1: ['Mill Name', 'Incoming Qty'],
            }
        else:
            return {
                0: ['Date'],
                1: ['Product Name'],
                2: ['Quantity (MT)'],
                3: ['Brand'],
            }

    def prepare_checks_1_title_values(self):
        picking_id = self.get_picking()
        picking_checks = self._get_product_qc_item_checks(picking_id)
        moves = self.get_moves()
        product_brand = self.product_id.brand_id.name if getattr(self.product_id, 'brand_id', False) and self.product_id.brand_id else ''
        vals = {
            'Date': picking_id.check_ids[0].create_date.date(),
            'Inspection Time & Humidity %': '',
            'Total Qty': self.get_pick_qty(),
            'Sale Order No': moves[0].sale_line_id.order_id.name if moves else '',
            'Inspection Qty': '',
            'GRN Number': picking_id.name,
            'Received Date': picking_id.date_done.date() if picking_id.date_done else '',
            'Car Number': self.get_car_no(),
            'Commodity Name': self.product_id.sub_product_category,
            'Country of Origin (Product)': self.product_id.country_of_origin.name,
            'Country of Origin': self.product_id.country_of_origin.name,
            'Mill Name': moves[0].purchase_line_id.order_id.mill if moves else '',
            'Mill Name (Product)': moves[0].purchase_line_id.order_id.mill if moves else '',
            'DO Number': picking_id.name,
            'Packing List QTY': self.get_pack_qty(),
            'Vessel Name': '',
            'PO Number': moves[0].purchase_line_id.order_id.name if moves else '',
            'Port of discharge': '',
            'ETA (Estimated Time Arrival)': picking_id.check_ids[-1].create_date.date() if picking_id.check_ids[-1].create_date else '',
            'Tracking No': picking_id.carrier_tracking_ref,
            'Actual Take Out Date': '',
            'AQL Limit & Level': '',
            'desc': '',
            'Supplier Name': picking_id.partner_id.name,
            'PR Number': moves[0].purchase_line_id.order_id.purchase_requests,
            'Customer Name': picking_id.partner_id.name,
            'Commodity': self.product_id.sub_product_category,
            'Inbound Date': picking_id.date_done.date() if picking_id.date_done else '',
            'Incoming Qty': self.get_pick_qty(),

            'Product Name': self.product_id.display_name,
            'Product with Lots': self.get_product_with_lot_name(),
            'Quantity (MT)': self.get_pick_qty(),
            'Brand': product_brand,
        }
        if picking_checks:
            picking_checks = picking_checks[0]

            start_date = picking_checks.inspection_start_date.strftime(
                "%Y-%m-%d %H:%M:%S") if picking_checks.inspection_start_date else ''
            end_date = picking_checks.inspection_end_date.strftime(
                "%Y-%m-%d %H:%M:%S") if picking_checks.inspection_end_date else ''

            inspection_time_humidity = ', '.join(
                value for value in [
                    f"{start_date} - {end_date}" if start_date or end_date else '',
                    picking_checks.time_humidity or '',
                ] if value
            )
            vals.update({
                'Inspection Time & Humidity %': inspection_time_humidity,
                'Vessel Name': picking_checks.vessel_name,
                'AQL Limit & Level': (picking_checks.aql_limit if picking_checks.aql_limit else "empty") + " / " + (picking_checks.aql_level if picking_checks.aql_level else "empty"),
                'Port of discharge': picking_checks.port_of_discharge,
                'Actual Take Out Date': picking_checks.actual_take_out_date,
                'AQL Level': picking_checks.aql_level or '',
                'AQL Limit': picking_checks.aql_limit or '',
                'Inspection Qty': picking_checks.inspect_qty,
                'Loading Line': picking_checks.load_line,
                'Inspection Level': picking_checks.inspection_level or '',
                'Sample Size': picking_checks.sample_size or '',
                'Accept Point': picking_checks.accept_point or '',
                'Reject Point': picking_checks.reject_point or '',
            })
        return vals

    def prepare_mill_test_summary(self):
        picking_id = self.get_picking()
        check_ids = picking_id.check_ids.filtered(
            lambda x: x.inspection_type == 'mill_test'
            and x.product_id == self.product_id
            and not x.point_id.is_view
            and x.quality_check_step == 1
        )
        pass_count = len(check_ids.filtered(lambda x: x.quality_state == 'pass' and not x.not_applicable))
        fail_count = len(check_ids.filtered(lambda x: x.quality_state == 'fail' and not x.not_applicable))
        not_applicable_count = len(check_ids.filtered(lambda x: x.not_applicable))
        picking_checks = self._get_product_qc_item_checks(picking_id)
        remark = ', '.join(filter(None, picking_checks.mapped('remark')))
        total_count = pass_count + fail_count + not_applicable_count
        pass_percent = round((pass_count / total_count) * 100, 2) if total_count else 0
        fail_percent = round((fail_count / total_count) * 100, 2) if total_count else 0
        not_applicable_percent = round((not_applicable_count / total_count) * 100, 2) if total_count else 0
        is_pass = pass_percent >= 40
        return {
            'rows': [
                {'title': 'Pass', 'count': pass_count, 'percent': pass_percent},
                {'title': 'Fail', 'count': fail_count, 'percent': fail_percent},
                {'title': 'Not Applicable', 'count': not_applicable_count, 'percent': not_applicable_percent},
                {'title': 'Total Checked', 'count': total_count, 'percent': ''},
                {'title': 'Result', 'count': 'Pass' if is_pass else 'Fail', 'percent': 'Fail' if not is_pass else 'Pass'},
            ],
            'remark': remark if remark else '',
        }

    def prepare_checks_1(self):
        picking_id = self.get_picking()
        vals = {}
        if picking_id.picking_type_id.code == 'outgoing':
            vals.update({'print_type': 'OutBound'})
        else:
            vals.update({'print_type': 'InBound'})
        vals.update({
            'titles': self.prepare_checks_1_titles(vals),
            'title_values': self.prepare_checks_1_title_values(),
        })
        self.prepare_checks(vals)
        return vals

    def prepare_checks(self, vals):
        picking_id = self.get_picking()
        check_ids = self._get_product_quality_checks()
        checks = self.env['quality.check']._read_group(
            domain=[
                ('id', 'in', check_ids.ids),
            ],
            groupby=['title'],
            aggregates=['id:array_agg'],
            order='sr_no:array_agg asc'
        )

        steps = [i.quality_check_step for i in check_ids]
        steps = sorted(set(steps))
        if not steps:
            raise ValidationError('Nothing Data to Show.')
        #
        for i, group in enumerate(checks):
            title, ids = group
            records = self.env['quality.check'].browse(ids).sorted('id')
            checks[i] = (title, records)  # replace ids with recordset
        #
        checks_display = []
        total_steps = {}
        for idx, (title, check_records) in enumerate(checks, start=1):

            # Generate Total Checks Qty
            for i in check_records:
                # initialize if key not exist
                if i.quality_check_step not in total_steps:
                    total_steps[i.quality_check_step] = [0, 0]

                if i.quality_state == 'pass':
                    if i.inspection_type == 'visual':
                        total_steps[i.quality_check_step][0] += i.check_number if i.check_number else int(i.number)
                    else:
                        total_steps[i.quality_check_step][0] += 1
                elif i.quality_state == 'fail':
                    if i.inspection_type == 'visual':
                        total_steps[i.quality_check_step][1] += i.check_number if i.check_number else int(i.number)
                    else:
                        total_steps[i.quality_check_step][1] += 1\

            checks_display.append({
                'idx': idx,
                'title': title,
                'sr': check_records[0].point_id.sr_no,
                'checks': self.extract_checks(check_records),
            })

        checks = update_check_sr(checks_display)
        total_steps = {str(step): values for step, values in total_steps.items()}
        if self.inspection_type == 'detailed':
            merge_count = 6 + (len(steps) * 2)
        elif self.inspection_type == 'visual':
            merge_count = 4 + (len(steps) * 2)
        else:
            merge_count = 3 + (len(steps) * 2)
        vals.update({
            'steps': steps,
            'steps_str': ordinal_map,
            'checks': checks,
            'merge_count': merge_count,
            'total_steps': total_steps,
            'mill_test_summary': self.prepare_mill_test_summary() if self.inspection_type == 'mill_test' else {},
        })

    def extract_checks(self, check_ids):
        checks = self.env['quality.check']._read_group(
            domain=[
                ('id', 'in', check_ids.ids),
            ],
            groupby=['point_id'],
            aggregates=['id:array_agg'],
            order='id:array_agg asc'
        )
        vals = []
        for i, group in enumerate(checks):
            point_id, check_ids = group
            if not point_id.is_view:
                cpy_check_ids = self.env['quality.check'].browse(check_ids)
                vals.append({
                    'note': html2plaintext(point_id.note or ''),
                    'steps': {str(check.quality_check_step): check.quality_state for check in cpy_check_ids},
                    'measure_no': cpy_check_ids[0].measure_no or cpy_check_ids[0].number,
                    'number' : cpy_check_ids[0].check_number,
                    'root_cause': cpy_check_ids[0].root_cause,
                    'issue_type': cpy_check_ids[0].issue_type,
                    'remark': cpy_check_ids[0].additional_note,
                })
        return vals
