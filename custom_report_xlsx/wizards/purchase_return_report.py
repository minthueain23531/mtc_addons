import base64
import xlsxwriter
from io import BytesIO
from odoo import api, fields, models, _
from odoo.exceptions import UserError, ValidationError


class PurchaseReturnReport(models.TransientModel):
    _name = 'purchase.return.report'
    _description = 'Purchase Return Report'

    def _company_id_domain(self):
        return [('id', 'in', self.env.user.company_ids.ids)]

    company_id = fields.Many2one(
        'res.company',
        string='Company',
        domain=_company_id_domain,
        default=lambda self: self.env.user.company_id,
    )

    date_from = fields.Date(
        string='Date From',
        required=True,
    )

    date_to = fields.Date(
        string='Date To',
        required=True,
    )

    vendor_ids = fields.Many2many(
        'res.partner',
        string='Vendors'
    )

    state = fields.Selection(
        selection=[
            ('draft', 'Draft'),
            ('submitted', 'Submitted'),
            ('approved', 'Approved'),
            ('returned', 'Returned'),
        ],
        string='Status',
    )

    category_id = fields.Many2one(
        'product.category',
        string='Category',
        domain="[('category_level', '=', 'level_1')]",
    )

    group_category_id = fields.Many2one(
        'product.category',
        string='Group Category',
    )

    sub_category_id = fields.Many2one(
        'product.category',
        string='Sub Category',
    )

    product_ids = fields.Many2many(
        'product.product',
        string='Products',
        domain="['|', ('company_id', '=', False), "
               "('company_id', '=', company_id)]",
    )

    purchase_order_ids = fields.Many2many(
        'purchase.order',
        string='Purchase Order No.',
    )

    order_type_id = fields.Many2one(
        'order.type',
        string='Order Type',
    )

    location_ids = fields.Many2many(
        'stock.location',
        string='Plant',
        domain="[('usage', '=', 'internal')]",
    )

    group_category_domain = fields.Char(
        compute='_compute_group_category_domain',
        store=False,
    )

    sub_category_domain = fields.Char(
        compute='_compute_sub_category_domain',
        store=False,
    )

    # ============================================================
    # Onchange
    # ============================================================

    @api.onchange('category_id')
    def _onchange_category_id(self):
        self.group_category_id = False
        self.sub_category_id = False

    @api.onchange('group_category_id')
    def _onchange_group_category_id(self):
        self.sub_category_id = False

    @api.constrains('date_from', 'date_to')
    def _check_date_range(self):
        for record in self:
            if (
                record.date_from
                and record.date_to
                and record.date_from > record.date_to
            ):
                raise ValidationError(
                    _('Date From must be on or before Date To.')
                )
    # ============================================================
    # Dynamic Domains
    # ============================================================

    @api.depends('category_id')
    def _compute_group_category_domain(self):
        for record in self:
            if record.category_id:
                record.group_category_domain = [
                    ('category_level', '=', 'level_2'),
                    ('parent_id', '=', record.category_id.id),
                ]
            else:
                record.group_category_domain = [
                    ('category_level', '=', 'level_2'),
                ]

    @api.depends('group_category_id')
    def _compute_sub_category_domain(self):
        for record in self:
            if record.group_category_id:
                record.sub_category_domain = [
                    ('category_level', '=', 'level_3'),
                    ('parent_id', '=', record.group_category_id.id),
                ]
            else:
                record.sub_category_domain = [
                    ('category_level', '=', 'level_3'),
                ]
    # ============================================================
    # Excel
    # ============================================================

    def print_report(self):
        self.ensure_one()

        xlsx_data = self.get_xlsx()
        attachment = self.env['ir.attachment'].create({
            'name': 'Purchase_Return_Report.xlsx',
            'type': 'binary',
            'datas': base64.b64encode(xlsx_data),
            'mimetype': (
                'application/vnd.openxmlformats-officedocument.'
                'spreadsheetml.sheet'
            ),
            'res_model': self._name,
            'res_id': self.id,
        })

        return {
            'type': 'ir.actions.act_url',
            'url': '/web/content/%s?download=true' % attachment.id,
            'target': 'new',
        }

    def get_data(self):
        self.ensure_one()

        # The base query already adds its WHERE clause before these filters.
        condition_str = " AND TRUE "

        # --------------------------------------------------------
        # Company
        # --------------------------------------------------------

        if self.company_id:
            condition_str += (
                " AND sr.company_id = %s"
                % self.company_id.id
            )

        query_params = []

        # --------------------------------------------------------
        # Date
        # --------------------------------------------------------

        if self.date_from:
            condition_str += " AND sr.date >= %s"
            query_params.append(self.date_from)

        if self.date_to:
            condition_str += " AND sr.date <= %s"
            query_params.append(self.date_to)

        # --------------------------------------------------------
        # Purchase Orders
        # --------------------------------------------------------

        if self.purchase_order_ids:
            order_ids = tuple(self.purchase_order_ids.ids)

            if len(order_ids) == 1:
                condition_str += (
                    " AND sr.po_id IN (%s)"
                    % order_ids[0]
                )
            else:
                condition_str += (
                    " AND sr.po_id IN %s"
                    % str(order_ids)
                )

        # --------------------------------------------------------
        # Order Type
        # --------------------------------------------------------

        if self.order_type_id:
            condition_str += (
                " AND sr.order_type = %s"
                % self.order_type_id.id
            )

        # --------------------------------------------------------
        # Location
        # --------------------------------------------------------

        if self.location_ids:
            location_ids = tuple(self.location_ids.ids)

            if len(location_ids) == 1:
                condition_str += (
                    " AND sp.location_dest_id IN (%s)"
                    % location_ids[0]
                )
            else:
                condition_str += (
                    " AND sp.location_dest_id IN %s"
                    % str(location_ids)
                )

        # --------------------------------------------------------
        # Vendor
        # --------------------------------------------------------

        if self.vendor_ids:
            vendor_ids = tuple(self.vendor_ids.ids)

            if len(vendor_ids) == 1:
                condition_str += (
                    " AND sr.partner_id IN (%s)"
                    % vendor_ids[0]
                )
            else:
                condition_str += (
                    " AND sr.partner_id IN %s"
                    % str(vendor_ids)
                )

        # --------------------------------------------------------
        # State
        # --------------------------------------------------------

        if self.state:
            condition_str += (
                " AND sr.state = '%s'"
                % self.state
            )

        # --------------------------------------------------------
        # Category
        # --------------------------------------------------------

        if self.sub_category_id:

            condition_str += (
                " AND ptl.categ_id = %s"
                % self.sub_category_id.id
            )

        elif self.group_category_id:

            sub_categories = self.env[
                'product.category'
            ].search([
                ('parent_id', '=', self.group_category_id.id),
                ('category_level', '=', 'level_3'),
            ])

            categ_ids = [
                self.group_category_id.id
            ] + sub_categories.ids

            if len(categ_ids) == 1:
                condition_str += (
                    " AND ptl.categ_id IN (%s)"
                    % categ_ids[0]
                )
            else:
                condition_str += (
                    " AND ptl.categ_id IN %s"
                    % str(tuple(categ_ids))
                )

        elif self.category_id:

            group_categories = self.env[
                'product.category'
            ].search([
                ('parent_id', '=', self.category_id.id),
                ('category_level', '=', 'level_2'),
            ])

            sub_categories = self.env[
                'product.category'
            ].search([
                ('parent_id', 'in', group_categories.ids),
                ('category_level', '=', 'level_3'),
            ])

            all_category_ids = (
                [self.category_id.id]
                + group_categories.ids
                + sub_categories.ids
            )

            if len(all_category_ids) == 1:
                condition_str += (
                    " AND ptl.categ_id IN (%s)"
                    % all_category_ids[0]
                )
            else:
                condition_str += (
                    " AND ptl.categ_id IN %s"
                    % str(tuple(all_category_ids))
                )

        # --------------------------------------------------------
        # Products
        # --------------------------------------------------------

        if self.product_ids:
            product_ids = tuple(self.product_ids.ids)

            if len(product_ids) == 1:
                condition_str += (
                    " AND srl.product_id IN (%s)"
                    % product_ids[0]
                )
            else:
                condition_str += (
                    " AND srl.product_id IN %s"
                    % str(product_ids)
                )

        # ========================================================
        # SQL
        # ========================================================

        query = """
SELECT
    sr.id AS return_id,
    COUNT(DISTINCT srl.id) AS product_line_count,
    TO_CHAR(sr.date, 'DD/MM/YYYY') AS purchase_return_date,
    sr.po_id AS po_id,
    sr.name AS purchase_return_no,
    ot.name AS order_type,
    sr.remark AS reason_for_return,
    partner.name AS vendor_name,

    /* Original receipt associated with the returned picking's refund bills. */
    STRING_AGG(DISTINCT spick.name, '/') AS goods_receipt_name,
    /* Returned picking shown by View Receipt Return. */
    STRING_AGG(DISTINCT rp.name, '/') AS goods_received_return_no,

    STRING_AGG(DISTINCT srl.product_code, '/') AS product_code,
    STRING_AGG(DISTINCT ptl.name->>'en_US', '/') AS product_name,
    STRING_AGG(DISTINCT ptl.specification, '/') AS specification,

    SUM(COALESCE(srl.quantity, 0)) AS goods_received_qty,

    SUM(COALESCE(srl.return_qty, 0)) AS returned_qty,

    SUM(COALESCE(srl.quantity, 0) - COALESCE(srl.return_qty, 0))
        AS balance_qty,

    STRING_AGG(DISTINCT uu.name->>'en_US', '/ ') AS uom,

    COALESCE(
        SUM(COALESCE(srl.return_qty, 0) * COALESCE(srl.cost, 0))
        / NULLIF(SUM(COALESCE(srl.return_qty, 0)), 0),
        0
    ) AS unit_price,

    SUM(COALESCE(srl.return_qty, 0) * COALESCE(srl.cost, 0))
        AS total_amount,

    po.name AS purchase_order_name,
    credit_note.name AS vendor_credit_note,

    CASE
        WHEN COUNT(*) FILTER (WHERE rp.state = 'done') = COUNT(*)
            THEN 'Done'
        WHEN COUNT(*) FILTER (WHERE rp.state = 'done') > 0
            THEN 'Partially Done'
        ELSE 'In-Progress'
    END AS status

FROM stock_return sr

INNER JOIN stock_return_line srl
    ON sr.id = srl.return_id

LEFT JOIN order_type ot
    ON ot.id = sr.order_type

INNER JOIN res_partner partner
    ON partner.id = sr.partner_id

INNER JOIN product_product pp
    ON pp.id = srl.product_id

INNER JOIN product_template ptl
    ON pp.product_tmpl_id = ptl.id

INNER JOIN product_category pc
    ON ptl.categ_id = pc.id

LEFT JOIN stock_picking spick
    ON spick.id = srl.picking_id

LEFT JOIN uom_uom uu
    ON uu.id = srl.uom_id


LEFT JOIN stock_picking rp
    ON rp.id = srl.return_picking_id

/* Purchase Order */
LEFT JOIN purchase_order po
    ON po.id = sr.po_id
LEFT JOIN (
    SELECT
        stock_picking_id,
        STRING_AGG(name, '/' ORDER BY id) AS name
    FROM account_move
    WHERE move_type = 'in_refund'
      AND stock_picking_id IS NOT NULL
    GROUP BY stock_picking_id
) credit_note
    ON credit_note.stock_picking_id = rp.id

/* First picking for location */
LEFT JOIN (
    SELECT DISTINCT ON (origin)
        origin,
        location_dest_id
    FROM stock_picking
    WHERE origin IS NOT NULL
    ORDER BY origin, id
) sp
    ON sp.origin = sr.name
WHERE sr.state NOT IN ('draft', 'cancel')
""" + condition_str + """
GROUP BY
    sr.id,
    sr.date,
    sr.po_id,
    sr.name,
    ot.name,
    sr.remark,
    partner.name,
    po.name,
    credit_note.name
ORDER BY
    sr.date,
    sr.id

        """

        self.env.cr.execute(query, query_params)

        records = self.env.cr.dictfetchall()

        if not records:
            raise UserError(
                _('There is no data.')
            )

        return records

    # ============================================================
    # Preview
    # ============================================================

    def action_preview(self):
        self.ensure_one()

        # Check whether report has data.
        self.get_data()

        return {
            'type': 'ir.actions.act_url',
            'url': '/purchase_return_report/preview?wizard_id=%s' % self.id,
            'target': 'new',
        }

    # ============================================================
    # XLSX
    # ============================================================

    def get_xlsx(self, response=None):
        self.ensure_one()

        records = self.get_data()

        excel = BytesIO()

        workbook = xlsxwriter.Workbook(
            excel,
            {'in_memory': True}
        )

        sheet = workbook.add_worksheet(
            'Purchase Detail'
        )

        # ========================================================
        # Styles
        # ========================================================

        title_style = workbook.add_format({
            'font_name': 'Arial',
            'font_size': 11,
            'valign': 'vcenter',
            'align': 'center',
            'bold': True,
            'bg_color': '#d3d3d3',
        })

        header_style = workbook.add_format({
            'font_name': 'Arial',
            'font_size': 10,
            'bold': True,
            'valign': 'vcenter',
            'align': 'center',
            'border': 1,
            'bg_color': '#d3d3d3',
            'text_wrap': True,
        })

        cell_style = workbook.add_format({
            'font_name': 'Arial',
            'font_size': 9,
            'valign': 'vcenter',
            'align': 'left',
            'border': 1,
        })

        center_style = workbook.add_format({
            'font_name': 'Arial',
            'font_size': 9,
            'valign': 'vcenter',
            'align': 'center',
            'border': 1,
        })

        number_style = workbook.add_format({
            'font_name': 'Arial',
            'font_size': 9,
            'valign': 'vcenter',
            'align': 'right',
            'border': 1,
            'num_format': '#,##0.00',
        })

        date_style = workbook.add_format({
            'font_name': 'Arial',
            'font_size': 9,
            'valign': 'vcenter',
            'align': 'center',
            'border': 1,
            'num_format': 'yyyy-mm-dd',
        })

        # ========================================================
        # Title / Date
        # ========================================================

        y_offset = 0

        # The report contains 19 columns (0 to 18).
        sheet.merge_range(
            y_offset,
            0,
            y_offset,
            18,
            'Purchase Return Report',
            title_style,
        )
        y_offset += 2
        sheet.write(y_offset,0,_('From'),header_style,)
        sheet.write(y_offset, 1, self.date_from.strftime("%d/%m/%Y") if self.date_from else '', center_style)
        y_offset += 1
        sheet.write(y_offset,0,_('To'),header_style,)
        sheet.write(y_offset, 1, self.date_to.strftime("%d/%m/%Y") if self.date_to else '', center_style)
        y_offset += 2
        # ========================================================
        # Headers
        # ========================================================

        headers = [
            _('Purchase Return Date'),
            _('Purchase Return No.'),
            _('Old PO No. '),
            _('Order Type'),
            _('Reason for Return'),
            _('Vendor'),
            _('Product Code'),
            _('Item Description'),
            _('Specification'),
            _('Goods Received Qty'),
            _('Returned Qty'),
            _('UOM'),
            _('Unit Price'),
            _('Total Return Amount'),
            _('Balance Qty'),
            _('Goods Received No.'),
            _('Goods Received Return No.'),
            _('Credit Note No.'),
            _('Status '),
        ]

        for col, header in enumerate(headers):
            sheet.write(
                y_offset,
                col,
                header,
                header_style,
            )

        header_row = y_offset

        # ========================================================
        # Data
        # ========================================================

        for item_no, record in enumerate(records, start=1):

            y_offset += 1

            values = [
                record.get('purchase_return_date') or '',
                record.get('purchase_return_no') or '',
                record.get('purchase_order_name') or '',
                record.get('order_type') or '',
                record.get('reason_for_return') or '',
                record.get('vendor_name') or '',
                record.get('product_code') or '',
                record.get('product_name') or '',
                record.get('specification') or '',
                record.get('goods_received_qty') or 0,
                record.get('returned_qty') or 0,
                record.get('uom') or '',
                record.get('unit_price') or 0,
                record.get('total_amount') or 0,
                record.get('balance_qty') or 0,
                record.get('goods_receipt_name') or '',
                record.get('goods_received_return_no') or '',
                record.get('vendor_credit_note') or '',
                record.get('status') or '',
            ]

            for col, value in enumerate(values):

                # ====================================================
                # Numeric columns
                # ====================================================
                if col in [9, 10, 12, 13, 14]:
                    sheet.write(
                        y_offset,
                        col,
                        value,
                        number_style,
                    )

                # ====================================================
                # Date columns
                # ====================================================
                elif col == 0:
                    sheet.write(
                        y_offset,
                        col,
                        value,
                        date_style,
                    )

                # ====================================================
                # Status
                # ====================================================
                elif col == 18:
                    sheet.write(
                        y_offset,
                        col,
                        value,
                        center_style,
                    )

                # ====================================================
                # Normal text
                # ====================================================
                else:
                    sheet.write(
                        y_offset,
                        col,
                        value,
                        cell_style,
                    )

        # ========================================================
        # Column Widths
        # ========================================================

        column_widths = {
            0: 16,  # Purchase Return Date
            1: 22,  # Purchase Return No.
            2: 18,  # Old PO No.
            3: 18,  # Order Type
            4: 32,  # Reason for Return
            5: 26,  # Vendor
            6: 16,  # Product Code
            7: 32,  # Item Description
            8: 28,  # Specification
            9: 18,  # Goods Received Qty
            10: 16,  # Returned Qty
            11: 12,  # UOM
            12: 16,  # Unit Price
            13: 22,  # Total Return Amount
            14: 16,  # Balance Qty
            15: 22,  # Goods Received No.
            16: 26,  # Goods Received Return No.
            17: 22,  # Credit Note No.
            18: 16,  # Status
        }
        for col, width in column_widths.items():
            sheet.set_column(
                col,
                col,
                width,
            )

        # ========================================================
        # Freeze / Filter
        # ========================================================

        sheet.freeze_panes(
            header_row + 1,
            0,
        )

        sheet.autofilter(
            header_row,
            0,
            header_row + len(records),
            len(headers) - 1,
        )

        # ========================================================
        # Close
        # ========================================================

        workbook.close()

        excel.seek(0)
        xlsx_data = excel.read()
        excel.close()

        if response:
            response.stream.write(xlsx_data)
            return None

        return xlsx_data
