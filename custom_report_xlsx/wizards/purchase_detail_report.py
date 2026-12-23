import xlsxwriter
from io import BytesIO
from odoo import api, fields, models, _
from odoo.exceptions import UserError


class PurchaseDetailReport(models.TransientModel):
    _name = 'purchase.detail.report'
    _description = 'Purchase Detail Report'

    # ============================================================
    # Fields
    # ============================================================

    def _company_id_domain(self):
        return [('id', 'in', self.env.user.company_ids.ids)]

    company_id = fields.Many2one(
        'res.company',
        string='Company',
        domain=_company_id_domain,
        default=lambda self: self.env.user.company_id,
    )

    date_from = fields.Date(
        string='Date From'
    )

    date_to = fields.Date(
        string='Date To'
    )

    vendor_ids = fields.Many2many(
        'res.partner',
        string='Vendors'
    )

    state = fields.Selection(
        selection=[
            ('draft', 'RFQ'),
            ('sent', 'RFQ Sent'),
            ('to approve', 'To Approve'),
            ('purchase', 'Purchase Order'),
            ('done', 'Locked'),
            ('cancel', 'Cancelled'),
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
    # Preview
    # ============================================================

    def action_preview(self):
        self.ensure_one()

        # Check whether report has data.
        self.get_data()

        return {
            'type': 'ir.actions.act_url',
            'url': '/purchase_detail_report/preview?wizard_id=%s' % self.id,
            'target': 'new',
        }

    # ============================================================
    # Excel
    # ============================================================

    def print_report(self):
        self.ensure_one()

        # Check whether report has data.
        self.get_data()

        return {
            'type': 'ir.actions.act_url',
            'url': (
                '/download/excel'
                '?id=%s'
                '&model=%s'
                '&report_name=%s'
            ) % (
                self.id,
                self._name,
                'Purchase Detail Report',
            ),
            'target': 'new',
        }

    # ============================================================
    # Get Report Data
    #
    # This is the SINGLE data source for:
    #   - Preview
    #   - Excel
    # ============================================================

    def get_data(self):
        self.ensure_one()

        condition_str = " "

        # --------------------------------------------------------
        # Company
        # --------------------------------------------------------

        if self.company_id:
            condition_str += (
                " AND pol.company_id = %s"
                % self.company_id.id
            )

        # --------------------------------------------------------
        # Date
        # --------------------------------------------------------

        if self.date_from and self.date_to:
            condition_str += (
                " AND TO_CHAR(po.date_order, 'YYYY-MM-DD') "
                "BETWEEN '%s' AND '%s'"
                % (
                    self.date_from,
                    self.date_to,
                )
            )

        # --------------------------------------------------------
        # Purchase Orders
        # --------------------------------------------------------

        if self.purchase_order_ids:
            order_ids = tuple(self.purchase_order_ids.ids)

            if len(order_ids) == 1:
                condition_str += (
                    " AND po.id IN (%s)"
                    % order_ids[0]
                )
            else:
                condition_str += (
                    " AND po.id IN %s"
                    % str(order_ids)
                )

        # --------------------------------------------------------
        # Order Type
        # --------------------------------------------------------

        if self.order_type_id:
            condition_str += (
                " AND po.order_type = %s"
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
                    " AND po.partner_id IN (%s)"
                    % vendor_ids[0]
                )
            else:
                condition_str += (
                    " AND po.partner_id IN %s"
                    % str(vendor_ids)
                )

        # --------------------------------------------------------
        # State
        # --------------------------------------------------------

        if self.state:
            condition_str += (
                " AND po.state = '%s'"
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
                    " AND pol.product_id IN (%s)"
                    % product_ids[0]
                )
            else:
                condition_str += (
                    " AND pol.product_id IN %s"
                    % str(product_ids)
                )

        # ========================================================
        # SQL
        # ========================================================

        query = """
            SELECT
                po.mi_names AS mi_no,
                po.mr_names AS mr_no,
                ot.name AS order_type,
                pr.request_type_ids AS request_type,
            
                pst.name AS purchase_sequence_type,
                pr.purchase_request_names AS purchase_request_no,
            
                CASE
                    WHEN NULLIF(TRIM(pr.purchase_request_dates), '') IS NULL
                        THEN NULL
                    WHEN TRIM(pr.purchase_request_dates) ~ '^\d{4}-\d{2}-\d{2}$'
                        THEN TO_CHAR(
                            TO_DATE(TRIM(pr.purchase_request_dates), 'YYYY-MM-DD'),
                            'DD/MM/YYYY'
                        )
                    ELSE pr.purchase_request_dates
                END AS pr_date,
            
                CASE
                    WHEN NULLIF(TRIM(pr.pr_required_dates), '') IS NULL
                        THEN NULL
                    WHEN TRIM(pr.pr_required_dates) ~ '^\d{4}-\d{2}-\d{2}$'
                        THEN TO_CHAR(
                            TO_DATE(TRIM(pr.pr_required_dates), 'YYYY-MM-DD'),
                            'DD/MM/YYYY'
                        )
                    ELSE pr.pr_required_dates
                END AS required_date,
            
                pr.name AS rfq_no,
            
                TO_CHAR(
                    pr.quotation_date,
                    'DD/MM/YYYY'
                ) AS rfq_date,
            
                po.psc_no AS psc_no,
            
                CASE
                    WHEN NULLIF(TRIM(po.psc_date), '') IS NULL
                        THEN NULL
                    WHEN TRIM(po.psc_date) ~ '^\d{4}-\d{2}-\d{2}$'
                        THEN TO_CHAR(
                            TO_DATE(TRIM(po.psc_date), 'YYYY-MM-DD'),
                            'DD/MM/YYYY'
                        )
                    ELSE po.psc_date
                END AS psc_date,
            
                po.quotation_name AS quotation_no,
                po.name AS order_no,
                po.reference_no AS reference_no,
            
                TO_CHAR(
                    po.reference_date,
                    'DD/MM/YYYY'
                ) AS reference_date,
            
                pl.packing_list AS packing_list,
                rcpt.receipt_no AS receipt_no,
				rcpt.location AS location,
                sr.name AS purchase_return,
            
                TO_CHAR(
                    po.date_order,
                    'DD/MM/YYYY'
                ) AS order_date,
            
                partner.code AS vendor_code,
                partner.name AS vendor_name,
                partner.ref AS vendor_reference,
            
                CONCAT_WS(
                    ', ',
                    NULLIF(partner.street, ''),
                    NULLIF(partner.street2, ''),
                    NULLIF(partner.city, ''),
                    NULLIF(state.name, ''),
                    NULLIF(partner.zip, ''),
                    NULLIF(country.name->>'en_US', '')
                ) AS vendor_address,
            
                tt.name AS trade_term,
                apt.name->>'en_US' AS payment_term,
                im.name AS invoice_method,
            
                pol.product_code AS sku_code,
                ptl.name->>'en_US' AS product_name,
            
                main_category.name AS main_category,
                group_category.name AS group_category,
                pc.name AS sub_category,
            
                pg.name AS grade,
                ptl.specification AS specification,
                ppc.name AS color,
                pb.name AS brand,
                pcountry.name->>'en_US' AS co,
            
                pr.standard AS standard,
            
                pol.product_qty AS po_qty,
                uu.name->>'en_US' AS uom,
            
                CASE po.tax_type
                    WHEN 'none' THEN 'None'
                    WHEN 'tax' THEN 'Tax'
                    ELSE ''
                END AS tax_type,
            
                rc.name AS currency,
            
                pol.price_unit AS unit_price,
                pol.price_subtotal AS subtotal_without_tax,
                pol.price_tax AS tax_amount,
                pol.price_total AS subtotal_with_tax,
            
                CASE
                    WHEN NULLIF(TRIM(po.shipment), '') IS NULL
                        THEN NULL
                    WHEN TRIM(po.shipment) ~ '^\d{4}-\d{2}-\d{2}$'
                        THEN TO_CHAR(
                            TO_DATE(TRIM(po.shipment), 'YYYY-MM-DD'),
                            'DD/MM/YYYY'
                        )
                    ELSE po.shipment
                END AS shipment_date,
            
                COALESCE(
                    pll.packing_qty,
                    0
                ) AS packing_list_qty,
            
                pol.qty_received AS received_qty,
                pol.qty_invoiced AS invoiced_qty,
            
                GREATEST(
                    pol.product_qty - pol.qty_received,
                    0
                ) AS grn_remaining_qty,
            
                CASE
                    WHEN po_received.total_po_qty > 0
                         AND po_received.total_received_qty
                             >= po_received.total_po_qty
                    THEN 'Done'
            
                    WHEN COALESCE(po_received.total_received_qty, 0) > 0
                         AND po_received.total_received_qty
                             < po_received.total_po_qty
                    THEN 'Pending'
            
                    ELSE 'Not yet'
                END AS status
            
            FROM purchase_order po
            
            INNER JOIN purchase_order_line pol
                ON po.id = pol.order_id
            
           /* Receipts and destination locations related to PO */
			LEFT JOIN (
			    SELECT
			        pl.purchase_order_id,
			        STRING_AGG(
			            DISTINCT sp.name,
			            ' / ' ORDER BY sp.name
			        ) AS receipt_no,
			        STRING_AGG(
			            DISTINCT sl.complete_name,
			            ', ' ORDER BY sl.complete_name
			        ) AS location
			    FROM packing_lists pl
			    INNER JOIN stock_picking sp
			        ON sp.packing_lists_id = pl.id
			    INNER JOIN stock_picking_type spt
			        ON spt.id = sp.picking_type_id
			    LEFT JOIN stock_location sl
			        ON sl.id = sp.location_dest_id
			    WHERE spt.code = 'incoming'
			    GROUP BY pl.purchase_order_id
			) rcpt
			    ON rcpt.purchase_order_id = po.id
            
            /* Vendor */
            INNER JOIN res_partner partner
                ON partner.id = po.partner_id
            
            LEFT JOIN res_country_state state
                ON state.id = partner.state_id
            
            LEFT JOIN res_country country
                ON country.id = partner.country_id
            
            /* Currency */
            INNER JOIN res_currency rc
                ON rc.id = pol.currency_id
            
            /* Product */
            INNER JOIN product_product pp
                ON pp.id = pol.product_id
            
            INNER JOIN product_template ptl
                ON pp.product_tmpl_id = ptl.id
            
            INNER JOIN product_category pc
                ON ptl.categ_id = pc.id
            
            LEFT JOIN product_category group_category
                ON group_category.id = pc.parent_id
            
            LEFT JOIN product_category main_category
                ON main_category.id = group_category.parent_id
            
            /* Purchase Requisition */
            LEFT JOIN purchase_requisition pr
                ON pr.id = po.requisition_id
            
            LEFT JOIN purchase_sequence_type pst
                ON pst.id = pr.purchase_sequence_type_id
            
            LEFT JOIN order_type ot
                ON ot.id = po.order_type
            
            /* Packing Lists */
            LEFT JOIN (
                SELECT
                    purchase_order_id,
                    STRING_AGG(
                        name,
                        '/' ORDER BY id
                    ) AS packing_list
                FROM packing_lists
                GROUP BY purchase_order_id
            ) pl
                ON pl.purchase_order_id = po.id
            
            /* Packing-list quantity per purchase-order line */
            LEFT JOIN (
                SELECT
                    purchase_line_id,
                    SUM(packing_qty) AS packing_qty
                FROM packing_lists_line
                GROUP BY purchase_line_id
            ) pll
                ON pll.purchase_line_id = pol.id
            
            /* Country of Origin */
            LEFT JOIN res_country pcountry
                ON pcountry.id = ptl.country_of_origin
            
            /* Trade Term */
            LEFT JOIN trade_term tt
                ON tt.id = po.trade_term_id
            
            /* Payment Term */
            LEFT JOIN account_payment_term apt
                ON apt.id = po.payment_term_id
            
            /* Product Grade */
            LEFT JOIN product_grade pg
                ON pg.id = ptl.product_grade
            
            /* Product Color */
            LEFT JOIN product_color ppc
                ON ppc.id = ptl.product_color
            
            /* Product Brand */
            LEFT JOIN product_brand pb
                ON pb.id = ptl.brand_id
            
            /* UOM */
            LEFT JOIN uom_uom uu
                ON uu.id = pol.product_uom
            
            /* PO receipt status */
            LEFT JOIN (
                SELECT
                    order_id,
                    SUM(product_qty) AS total_po_qty,
                    SUM(qty_received) AS total_received_qty
                FROM purchase_order_line
                GROUP BY order_id
            ) po_received
                ON po_received.order_id = po.id
            
            LEFT JOIN stock_return sr
                ON sr.po_id = po.id
            
            LEFT JOIN invoice_method im
                ON im.id = pr.invoice_method
            
            WHERE po.state NOT IN ('draft', 'cancel')
        """ + condition_str + """
            ORDER BY po.date_order
        """

        self.env.cr.execute(query)

        records = self.env.cr.dictfetchall()

        if not records:
            raise UserError(
                _('There is no data.')
            )

        return records

    # ============================================================
    # XLSX
    # ============================================================

    def get_xlsx(self, response):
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

        # ========================================================
        # Title / Date
        # ========================================================

        y_offset = 0

        # 52 columns = 0 to 51
        sheet.merge_range(
            y_offset,
            0,
            y_offset,
            51,
            'Purchase Detail Report',
            title_style,
        )

        y_offset += 2

        sheet.write(
            y_offset,
            0,
            _('From'),
            header_style,
        )
        sheet.write(
            y_offset, 1,
            self.date_from.strftime('%d/%m/%Y') if self.date_from else '',
            cell_style,
        )

        y_offset += 1

        sheet.write(
            y_offset,
            0,
            _('To'),
            header_style,
        )

        sheet.write(
            y_offset, 1,
            self.date_to.strftime('%d/%m/%Y') if self.date_to else '',
            cell_style,
        )

        y_offset += 2

        # ========================================================
        # Headers
        # ========================================================

        headers = [
            _('MI No.'),
            _('MR No.'),
            _('Order Type'),
            _('Request Type'),
            _('Purchase Sequence Type'),
            _('Purchase Request No.'),
            _('PR Date'),
            _('Required Date'),
            _('RFQ No.'),
            _('RFQ Date'),
            _('PSC No.'),
            _('PSC Date'),
            _('Quotation No.'),
            _('Order No.'),
            _('Reference No.'),
            _('Reference Date'),
            _('Packing List'),
            _('Receipt No.'),
            _('Purchase Return No.'),
            _('Order Date'),
            _('Vendor Code'),
            _('Vendor Name'),
            _('Vendor Reference'),
            _('Vendor Address'),
            _('Trade Term'),
            _('Payment Term'),
            _('Invoicing Method'),
            _('Item No.'),
            _('SKU Code'),
            _('Product Name'),
            _('Main Category'),
            _('Group Category'),
            _('Sub Category'),
            _('Grade'),
            _('Specification'),
            _('Color'),
            _('Brand'),
            _('CO'),
            _('Standard'),
            _('PO Qty'),
            _('UOM'),
            _('Tax Type'),
            _('Currency'),
            _('Unit Price'),
            _('Subtotal Without Tax'),
            _('Tax Amount'),
            _('Subtotal With Tax'),
            _('Shipment Date'),
            _('Packing List Qty'),
            _('Received Qty'),
            _('Invoiced Qty'),
            _('GRN Remaining Qty'),
            _('Location'),
            _('Status'),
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
                record.get('mi_no') or '',
                record.get('mr_no') or '',
                record.get('order_type') or '',
                record.get('request_type') or '',
                record.get('purchase_sequence_type') or '',
                record.get('purchase_request_no') or '',
                record.get('pr_date') or '',
                record.get('required_date') or '',
                record.get('rfq_no') or '',
                record.get('rfq_date') or '',
                record.get('psc_no') or '',
                record.get('psc_date') or '',
                record.get('quotation_no') or '',
                record.get('order_no') or '',
                record.get('reference_no') or '',
                record.get('reference_date') or '',
                record.get('packing_list') or '',
                record.get('receipt_no') or '',
                record.get('purchase_return') or '',
                record.get('order_date') or '',
                record.get('vendor_code') or '',
                record.get('vendor_name') or '',
                record.get('vendor_reference') or '',
                record.get('vendor_address') or '',
                record.get('trade_term') or '',
                record.get('payment_term') or '',
                record.get('invoice_method') or '',
                item_no,
                record.get('sku_code') or '',
                record.get('product_name') or '',
                record.get('main_category') or '',
                record.get('group_category') or '',
                record.get('sub_category') or '',
                record.get('grade') or '',
                record.get('specification') or '',
                record.get('color') or '',
                record.get('brand') or '',
                record.get('co') or '',
                record.get('standard') or '',
                record.get('po_qty') or 0,
                record.get('uom') or '',
                record.get('tax_type') or '',
                record.get('currency') or '',
                record.get('unit_price') or 0,
                record.get('subtotal_without_tax') or 0,
                record.get('tax_amount') or 0,
                record.get('subtotal_with_tax') or 0,
                record.get('shipment_date') or '',
                record.get('packing_list_qty') or 0,
                record.get('received_qty') or 0,
                record.get('invoiced_qty') or 0,
                record.get('grn_remaining_qty') or 0,
                record.get('location') or '',
                record.get('status') or '',
            ]

            for col, value in enumerate(values):

                # ====================================================
                # Numeric columns
                # ====================================================
                if col in [
                    27,  # Item No.
                    37,  # PO Qty
                    41,  # Unit Price
                    42,  # Subtotal Without Tax
                    43,  # Tax Amount
                    44,  # Subtotal With Tax
                    46,  # Packing List Qty
                    47,  # Received Qty
                    48,  # Invoiced Qty
                    49,  # GRN Remaining Qty
                ]:
                    sheet.write(
                        y_offset,
                        col,
                        value,
                        number_style,
                    )

                # ====================================================
                # Date columns
                # ====================================================
                elif col in [
                    6,  # PR Date
                    7,  # Required Date
                    9,  # RFQ Date
                    11,  # PSC Date
                    15,  # Reference Date
                    19,  # Order Date
                    45,  # Shipment Date
                ]:
                    sheet.write(
                        y_offset,
                        col,
                        value,
                        center_style,
                    )

                # ====================================================
                # Status
                # ====================================================
                elif col == 51:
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
            0: 15,  # MI No.
            1: 15,  # MR No.
            2: 18,  # Order Type
            3: 18,  # Request Type
            4: 22,  # Purchase Sequence Type
            5: 20,  # Purchase Request No.
            6: 13,  # PR Date
            7: 15,  # Required Date
            8: 15,  # RFQ No.
            9: 13,  # RFQ Date
            10: 15,  # PSC No.
            11: 13,  # PSC Date
            12: 18,  # Quotation No.
            13: 18,  # Order No.
            14: 18,  # Reference No.
            15: 15,  # Reference Date
            16: 25,  # Packing List
            17: 30,  # Receipt No.
            18: 30,  # Purchase Return No.
            19: 13,  # Order Date
            20: 15,  # Vendor Code
            21: 25,  # Vendor Name
            22: 20,  # Vendor Reference
            23: 40,  # Vendor Address
            24: 18,  # Trade Term
            25: 20,  # Payment Term
            26: 18,  # Invoicing Method
            27: 10,  # Item No.
            28: 18,  # SKU Code
            29: 30,  # Product Name
            30: 25,  # Category
            31: 25,  # Category
            32: 25,  # Category
            33: 18,  # Grade
            34: 30,  # Specification
            35: 18,  # Color
            36: 18,  # Brand
            37: 15,  # CO
            38: 20,  # Standard
            39: 14,  # PO Qty
            40: 12,  # UOM
            41: 14,  # Tax Type
            42: 12,  # Currency
            43: 15,  # Unit Price
            44: 20,  # Subtotal Without Tax
            45: 15,  # Tax Amount
            46: 20,  # Subtotal With Tax
            47: 15,  # Shipment Date
            48: 15,  # Packing List Qty
            49: 15,  # Received Qty
            50: 15,  # Invoiced Qty
            51: 20,  # GRN Remaining Qty
            52: 20,  # Location
            53: 12,  # Status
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

        response.stream.write(
            excel.read()
        )

        excel.close()
