import xlsxwriter
from odoo import api, models, fields, _
from odoo.exceptions import UserError
from io import BytesIO


class SaleRegistryReportInvoice(models.TransientModel):
    _name = 'sale.registry.report.invoice'
    _description = 'Sale Registry List (Invoice Based)'

    def _company_id_domain(self):
        return [('id', 'in', self.env.user.company_ids.ids)]

    company_id = fields.Many2one(
        'res.company',
        'Company',
        domain=_company_id_domain,
        default=lambda self: self.env.user.company_id.id
    )
    date_from = fields.Date(string="Date From", required=True)
    date_to = fields.Date(string="Date To", required=True)

    employee_ids = fields.Many2many('hr.employee', string='Sales Person')
    customer_ids = fields.Many2many(
        'res.partner',
        string='Customer',
        domain=[('customer_rank', '>', 0), ('active', '=', True)]
    )
    sale_team_ids = fields.Many2many('crm.team', string="Sale Team")
    sale_type_ids = fields.Many2many('sales.types', string='Sales Type')
    customer_type_ids = fields.Many2many('res.partner.type', string="Customer Type")
    region_ids = fields.Many2many('res.country.state', string="Region", domain=[('country_id.code', '=', 'MM')])
    product_ids = fields.Many2many('product.product', string="Products")
    tax_type = fields.Selection([('non', 'Type B'), ('tax', 'Type A')], string="Voucher Type")
    order_type_ids = fields.Many2many('order.type', string='Order Type')
    industry_ids = fields.Many2many('res.partner.industry', string='Industry')

    invoice_state = fields.Selection([
        ('draft', 'Draft'),
        ('posted', 'Posted'),
        ('cancel', 'Cancelled'),
    ], string='Invoice State')

    category_id = fields.Many2one(
        comodel_name="product.category",
        string="Category",
        domain="[('category_level', '=', 'level_1')]"
    )

    group_category_id = fields.Many2one(
        comodel_name="product.category",
        string="Group Category"
    )

    sub_category_id = fields.Many2one(
        comodel_name="product.category",
        string="Sub Category"
    )

    group_category_domain = fields.Char(compute='_compute_group_category_domain', store=False)
    sub_category_domain = fields.Char(compute='_compute_sub_category_domain', store=False)

    @api.onchange('category_id')
    def _onchange_category_id(self):
        self.group_category_id = False
        self.sub_category_id = False

    @api.onchange('group_category_id')
    def _onchange_group_category_id(self):
        self.sub_category_id = False

    @api.depends('category_id')
    def _compute_group_category_domain(self):
        for record in self:
            if record.category_id:
                record.group_category_domain = [
                    ('category_level', '=', 'level_2'),
                    ('parent_id', '=', record.category_id.id)
                ]
            else:
                record.group_category_domain = [('category_level', '=', 'level_2')]

    @api.depends('group_category_id')
    def _compute_sub_category_domain(self):
        for record in self:
            if record.group_category_id:
                record.sub_category_domain = [
                    ('category_level', '=', 'level_3'),
                    ('parent_id', '=', record.group_category_id.id)
                ]
            else:
                record.sub_category_domain = [('category_level', '=', 'level_3')]

    @api.constrains('date_from', 'date_to')
    def _check_dates(self):
        for record in self:
            if record.date_from and record.date_to:
                if record.date_from > record.date_to:
                    raise UserError(_('Date From cannot be later than Date To.'))

    def print_report(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_url',
            'url': '/sale_registry_report_invoice/download/excel?id=%s' % self.id,
            'target': 'new',
        }

    # Preview
    def action_preview(self):
        self.ensure_one()
        # Check whether report has data.
        self.get_data()
        return {
            'type': 'ir.actions.act_url',
            'url': '/sale_registry_report_invoice/preview?wizard_id=%s' % self.id,
            'target': 'new',
        }

    def get_data(self):
        condition_str = ""

        if self.company_id:
            condition_str += " AND am.company_id = " + str(self.company_id.id)

        if self.date_from and self.date_to:
            condition_str += " AND am.invoice_date BETWEEN '{}' AND '{}'".format(
                str(self.date_from), str(self.date_to)
            )

        if self.customer_ids:
            cust_ids = tuple(self.customer_ids.ids)
            if len(cust_ids) == 1:
                condition_str += " AND am.partner_id IN ({})".format(cust_ids[0])
            else:
                condition_str += " AND am.partner_id IN {}".format(cust_ids)

        if self.employee_ids:
            emp_ids = tuple(self.employee_ids.ids)
            if len(emp_ids) == 1:
                condition_str += " AND he.id IN ({})".format(emp_ids[0])
            else:
                condition_str += " AND he.id IN {}".format(emp_ids)

        if self.sale_team_ids:
            team_ids = tuple(self.sale_team_ids.ids)
            if len(self.sale_team_ids) == 1:
                condition_str += " AND am.team_id IN ({})".format(team_ids[0])
            else:
                condition_str += " AND am.team_id IN {}".format(team_ids)

        if self.customer_type_ids:
            type_ids = tuple(self.customer_type_ids.ids)
            if len(self.customer_type_ids) == 1:
                condition_str += " AND partner.partner_type_id IN ({})".format(type_ids[0])
            else:
                condition_str += " AND partner.partner_type_id IN {}".format(type_ids)

        if self.region_ids:
            region_ids = tuple(self.region_ids.ids)
            if len(self.region_ids) == 1:
                condition_str += " AND partner.state_id IN ({})".format(region_ids[0])
            else:
                condition_str += " AND partner.state_id IN {}".format(region_ids)

        # Category filter - hierarchical
        if self.sub_category_id:
            condition_str += " AND ptl.categ_id = " + str(self.sub_category_id.id)
        elif self.group_category_id:
            sub_categories = self.env['product.category'].search([
                ('parent_id', '=', self.group_category_id.id),
                ('category_level', '=', 'level_3')
            ])
            if sub_categories:
                categ_ids = tuple([self.group_category_id.id] + sub_categories.ids)
                if len(categ_ids) == 1:
                    condition_str += " AND ptl.categ_id IN ({})".format(categ_ids[0])
                else:
                    condition_str += " AND ptl.categ_id IN {}".format(categ_ids)
            else:
                condition_str += " AND ptl.categ_id = " + str(self.group_category_id.id)
        elif self.category_id:
            group_categories = self.env['product.category'].search([
                ('parent_id', '=', self.category_id.id),
                ('category_level', '=', 'level_2')
            ])
            sub_categories = self.env['product.category'].search([
                ('parent_id', 'in', group_categories.ids),
                ('category_level', '=', 'level_3')
            ])
            all_category_ids = [self.category_id.id] + group_categories.ids + sub_categories.ids
            if all_category_ids:
                categ_ids = tuple(all_category_ids)
                if len(categ_ids) == 1:
                    condition_str += " AND ptl.categ_id IN ({})".format(categ_ids[0])
                else:
                    condition_str += " AND ptl.categ_id IN {}".format(categ_ids)

        if self.product_ids:
            prod_ids = tuple(self.product_ids.ids)
            if len(self.product_ids) == 1:
                condition_str += " AND aml.product_id IN ({})".format(prod_ids[0])
            else:
                condition_str += " AND aml.product_id IN {}".format(prod_ids)

        if self.invoice_state:
            condition_str += " AND am.state = '{}'".format(self.invoice_state)

        # Sales Type
        if self.sale_type_ids:
            sale_type_ids = tuple(self.sale_type_ids.ids)
            if len(sale_type_ids) == 1:
                condition_str += " AND st.id = {}".format(sale_type_ids[0])
            else:
                condition_str += " AND st.id IN {}".format(sale_type_ids)

        # Order Type
        if self.order_type_ids:
            order_type_ids = tuple(self.order_type_ids.ids)
            if len(order_type_ids) == 1:
                condition_str += " AND ot.id = {}".format(order_type_ids[0])
            else:
                condition_str += " AND ot.id IN {}".format(order_type_ids)

        # Industry
        if self.industry_ids:
            industry_ids = tuple(self.industry_ids.ids)
            if len(industry_ids) == 1:
                condition_str += """
                    AND EXISTS (
                        SELECT 1
                        FROM res_partner_res_partner_industry_rel pir
                        WHERE pir.res_partner_id = partner.id
                          AND pir.res_partner_industry_id = {}
                    )
                """.format(industry_ids[0])
            else:
                condition_str += """
                    AND EXISTS (
                        SELECT 1
                        FROM res_partner_res_partner_industry_rel pir
                        WHERE pir.res_partner_id = partner.id
                          AND pir.res_partner_industry_id IN {}
                    )
                """.format(industry_ids)

        # Invoice State
        if self.invoice_state:
            condition_str += " AND am.state = '{}'".format(self.invoice_state)

        # Voucher Type
        if self.tax_type:
            condition_str += " AND am.tax_type = '{}'".format(self.tax_type)
        query = """
            SELECT
                TO_CHAR(am.create_date, 'DD/MM/YYYY') AS creation_date,
                TO_CHAR(am.invoice_date, 'DD/MM/YYYY') AS invoice_date,
            
                COALESCE((
                    SELECT sw2.name
                    FROM sale_order_line_invoice_rel r
                    JOIN sale_order_line sol2 ON sol2.id = r.order_line_id
                    JOIN stock_warehouse sw2 ON sw2.id = sol2.warehouse_id
                    WHERE r.invoice_line_id IN (
                        SELECT id
                        FROM account_move_line
                        WHERE move_id = am.id
                    )
                    LIMIT 1
                ), '') AS plant,
            
                COALESCE((
                    SELECT ot2.name
                    FROM sale_order_line_invoice_rel r
                    JOIN sale_order_line sol2 ON sol2.id = r.order_line_id
                    JOIN sale_order so2 ON so2.id = sol2.order_id
                    JOIN order_type ot2 ON ot2.id = so2.order_type
                    WHERE r.invoice_line_id IN (
                        SELECT id
                        FROM account_move_line
                        WHERE move_id = am.id
                    )
                    LIMIT 1
                ), '') AS sale_order_type,
            
                COALESCE(ct.name->>'en_US', '') AS sale_team,
                COALESCE(partner_type.type, '') AS customer_type,
            
                (
                    SELECT STRING_AGG(industry.name->>'en_US', ', ')
                    FROM res_partner_res_partner_industry_rel partner_industry_rel
                    INNER JOIN res_partner_industry industry
                        ON industry.id = partner_industry_rel.res_partner_industry_id
                    WHERE partner_industry_rel.res_partner_id = partner.id
                ) AS industry,
            
                COALESCE(country_state.name, '') AS region,
                COALESCE(doc_curr.name, 'MMK') AS document_currency,
                COALESCE(partner.code, '') AS customer_code,
                partner.name AS customer_name,
                COALESCE(payment_term.name->>'en_US', '') AS payment_term_description,
                am.name AS invoice_no,
                am.move_type AS move_type,
            
                COALESCE((
                    SELECT so2.name
                    FROM sale_order_line_invoice_rel r
                    JOIN sale_order_line sol2 ON sol2.id = r.order_line_id
                    JOIN sale_order so2 ON so2.id = sol2.order_id
                    WHERE r.invoice_line_id IN (
                        SELECT id
                        FROM account_move_line
                        WHERE move_id = am.id
                    )
                    LIMIT 1
                ), '') AS sales_order,
            
                CASE
                    WHEN am.stock_picking_id IS NOT NULL THEN (
                        SELECT sp2.name
                        FROM stock_picking sp2
                        WHERE sp2.id = am.stock_picking_id
                        LIMIT 1
                    )
                    ELSE (
                        SELECT STRING_AGG(sp.name, ', ' ORDER BY sp.name)
                        FROM stock_picking sp
                        INNER JOIN move_pick_rel amsp
                            ON amsp.pick_id = sp.id
                        WHERE amsp.move_id = am.id
                    )
                END AS delivery_no,
            
                COALESCE(he.name, '') AS sales_person,
                COALESCE(pc.sub_name, '') AS material_group,
                COALESCE(pp.default_code, '') AS material_code,
                COALESCE(ptl.name->>'en_US', '') AS material_description,
                COALESCE(pg.name, '') AS grading,
            
                ptl.size AS diameter,
                ptl.density AS density,
                ptl.thick AS thickness,
                ptl.width AS width,
                ptl.length AS length,
            
                CASE WHEN ptl.type = 'service' THEN COALESCE(aml.quantity, 0)
                    ELSE COALESCE(NULLIF(SPLIT_PART(TRIM(doc_sm.ground_qty), ' ', 1), '')::NUMERIC, 0)
                END AS sale_qty,
                CASE WHEN ptl.type = 'service' THEN COALESCE(sale_uom.name->>'en_US', '')
                    ELSE COALESCE(NULLIF(SPLIT_PART(TRIM(doc_sm.ground_qty), ' ', 2), ''), '')
                END AS sale_uom_id,
                CASE WHEN ptl.type = 'service' THEN COALESCE(aml.quantity, 0)
                    ELSE COALESCE(doc_sm.quantity, 0)
                END AS doc_quantity,
                CASE WHEN ptl.type = 'service' THEN COALESCE(sale_uom.name->>'en_US', '')
                    ELSE COALESCE(doc_uom.name->>'en_US', '')
                END AS product_uom,
                CASE WHEN ptl.type = 'service' THEN COALESCE(aml.quantity, 0)
                    ELSE COALESCE(doc_sm.quantity * COALESCE(base_uom.factor, 1.0)
                        / NULLIF(COALESCE(doc_uom.factor, 1.0), 0), 0)
                END AS base_quantity,
                CASE WHEN ptl.type = 'service' THEN COALESCE(sale_uom.name->>'en_US', '')
                    ELSE COALESCE(base_uom.name->>'en_US', '')
                END AS base_uom_name,
            
                aml.price_unit AS sales_unit_price,
            
                CASE
                    WHEN ptl.service_product_type = 'is_tc_product' THEN 0
                    WHEN am.currency_id = company_curr.id
                        THEN COALESCE(aml.price_subtotal, 0)
                    ELSE
                        COALESCE(aml.price_subtotal, 0)
                        * COALESCE(am.exchange_rate, 1.0)
                END AS net_amount_mmk,
            
                CASE
                    WHEN ptl.service_product_type = 'is_tc_product' THEN 0
                    WHEN am.currency_id = company_curr.id THEN
                        COALESCE(
                            NULLIF(aml.discount_amt, 0),
                            (COALESCE(aml.quantity, 0)
                             * COALESCE(aml.price_unit, 0)
                             * COALESCE(aml.discount, 0) / 100),
                            0
                        )
                    ELSE
                        COALESCE(
                            NULLIF(aml.discount_amt, 0),
                            (COALESCE(aml.quantity, 0)
                             * COALESCE(aml.price_unit, 0)
                             * COALESCE(aml.discount, 0) / 100),
                            0
                        ) * COALESCE(am.exchange_rate, 1.0)
                END AS discount_amount_mmk,
            
                CASE
                    WHEN ptl.service_product_type = 'is_tc_product' THEN 0
                    WHEN am.currency_id = company_curr.id
                        THEN (aml.price_total - aml.price_subtotal)
                    ELSE
                        (aml.price_total - aml.price_subtotal)
                        * COALESCE(am.exchange_rate, 1.0)
                END AS commercial_tax_mmk,
            
                (
                    CASE
                        WHEN ptl.service_product_type = 'is_tc_product' THEN 0
                        WHEN am.currency_id = company_curr.id
                            THEN COALESCE(aml.price_subtotal, 0)
                        ELSE
                            COALESCE(aml.price_subtotal, 0)
                            * COALESCE(am.exchange_rate, 1.0)
                    END
                    +
                    CASE
                        WHEN ptl.service_product_type = 'is_tc_product' THEN
                            CASE
                                WHEN am.currency_id = company_curr.id
                                    THEN COALESCE(aml.price_subtotal, 0)
                                ELSE
                                    COALESCE(aml.price_subtotal, 0)
                                    * COALESCE(am.exchange_rate, 1.0)
                            END
                        ELSE 0
                    END
                    +
                    CASE
                        WHEN ptl.service_product_type = 'is_tc_product' THEN 0
                        WHEN am.currency_id = company_curr.id
                            THEN COALESCE(aml.price_total - aml.price_subtotal, 0)
                        ELSE
                            COALESCE(aml.price_total - aml.price_subtotal, 0)
                            * COALESCE(am.exchange_rate, 1.0)
                    END
                ) AS total_amount_mmk,
            
                -- Document Currency Amounts
                'MMK' AS local_currency,
            
                CASE
                    WHEN ptl.service_product_type = 'is_tc_product' THEN 0
                    ELSE aml.price_subtotal
                END AS net_amount,
            
                CASE
                    WHEN ptl.service_product_type = 'is_tc_product' THEN 0
                    ELSE (aml.quantity * aml.price_unit * aml.discount / 100)
                END AS discount_amount,
            
                CASE
                    WHEN ptl.service_product_type = 'is_tc_product' THEN 0
                    ELSE (aml.price_total - aml.price_subtotal)
                END AS commercial_tax,
            
                CASE
                    WHEN ptl.service_product_type = 'is_tc_product'
                        THEN aml.price_subtotal
                    ELSE aml.price_total
                END AS total_amount,
            
                COALESCE(am.exchange_rate, 1.0) AS exchange_rate,
            
                (
                    'Order confirmed on '
                    || COALESCE(TO_CHAR(so.date_order, 'DD/MM/YYYY'), 'N/A')
                    || ', loading at ' || COALESCE(so.loading_at, 'N/A')
                    || ', unloading to ' || COALESCE(so.unloading_at, 'N/A')
                    || ', other service: ' || COALESCE(so.other_service, 'N/A')
                    || ', contact info: ' || COALESCE(so.contact_info, 'N/A')
                    || ', truck info: ' || COALESCE(so.truck_info, 'N/A')
                ) AS form_header,
            
                COALESCE(approver.login, '') AS approved_by,
            
                CASE
                    WHEN am.payment_state = 'paid' THEN 'Clear'
                    WHEN am.payment_state = 'partial' THEN 'Partial'
                    WHEN am.payment_state = 'not_paid' THEN 'Not clear'
                    ELSE 'Not clear'
                END AS accounting_document_status,
            
                CASE
                    WHEN am.state = 'draft' THEN 'B'
                    WHEN am.state = 'posted' THEN 'A'
                    WHEN am.state = 'cancel' THEN 'X'
                    ELSE 'B'
                END AS status,
            
                CASE
                    WHEN am.state = 'draft' THEN 'To be posted'
                    WHEN am.state = 'posted' THEN 'Completed'
                    WHEN am.state = 'cancel' THEN 'Cancelled'
                    ELSE 'Draft'
                END AS status_description,
            
                COALESCE(creator.login, '') AS created_by,
                COALESCE(am.ref, '') AS cust_reference,
                am.id AS invoice_id,
                aml.id AS invoice_line_id,
                pp.id AS product_id,
                COALESCE(ptl.formula_type, '') AS formula_type
            
            FROM account_move am
            
            INNER JOIN account_move_line aml
                ON am.id = aml.move_id
            
            LEFT JOIN hr_employee he
                ON he.id = am.employee_id
            
            LEFT JOIN res_users creator
                ON creator.id = am.create_uid
            
            LEFT JOIN res_users approver
                ON approver.id = am.invoice_user_id
            
            LEFT JOIN sale_order_line_invoice_rel solir
                ON solir.invoice_line_id = aml.id
            
            LEFT JOIN sale_order_line sol
                ON sol.id = solir.order_line_id
            
            LEFT JOIN sale_order so
                ON so.id = sol.order_id
            
            LEFT JOIN sales_types st
                ON st.id = so.sales_types_id
            
            LEFT JOIN order_type ot
                ON ot.id = so.order_type
            
            LEFT JOIN stock_warehouse sw
                ON sw.id = sol.warehouse_id
            
            INNER JOIN res_partner partner
                ON partner.id = am.partner_id
            
            LEFT JOIN res_partner_type partner_type
                ON partner.partner_type_id = partner_type.id
            
            LEFT JOIN res_country_state country_state
                ON partner.state_id = country_state.id
            
            LEFT JOIN product_product pp
                ON pp.id = aml.product_id
            
            LEFT JOIN product_template ptl
                ON pp.product_tmpl_id = ptl.id
            
            LEFT JOIN product_grade pg
                ON ptl.product_grade = pg.id
            
            LEFT JOIN product_category pc
                ON ptl.categ_id = pc.id
            
            -- Invoice line UOM
            LEFT JOIN uom_uom sale_uom
                ON sale_uom.id = aml.product_uom_id
            LEFT JOIN (
                SELECT amsp.move_id, sm.product_id,
                    SUM(sm.quantity) AS quantity,
                    MIN(sm.product_uom) AS product_uom,
                    MIN(sm.ground_qty) AS ground_qty
                FROM stock_move sm
                INNER JOIN move_pick_rel amsp ON amsp.pick_id = sm.picking_id
                GROUP BY amsp.move_id, sm.product_id
            ) doc_sm
                ON doc_sm.move_id = am.id
                AND doc_sm.product_id = aml.product_id
            LEFT JOIN uom_uom doc_uom ON doc_uom.id = doc_sm.product_uom
            LEFT JOIN uom_uom base_uom ON base_uom.id = ptl.uom_id
            
            LEFT JOIN res_currency doc_curr
                ON doc_curr.id = am.currency_id
            
            LEFT JOIN res_company comp
                ON comp.id = am.company_id
            
            LEFT JOIN res_currency company_curr
                ON company_curr.id = comp.currency_id
            
            LEFT JOIN crm_team ct
                ON ct.id = am.team_id
            
            LEFT JOIN account_payment_term payment_term
                ON payment_term.id = am.invoice_payment_term_id
            
            WHERE am.move_type IN ('out_invoice', 'out_refund')
              AND am.state != 'cancel'
              AND aml.tax_line_id IS NULL
              AND aml.product_id IS NOT NULL
              """ + condition_str + """
            ORDER BY am.invoice_date DESC, am.name, aml.sequence
        """

        self.env.cr.execute(query)
        records = self.env.cr.dictfetchall()

        if not records:
            raise UserError(_('There is no data available for the selected criteria.'))

        return records

    def _prepare_report_data(self):
        records = self.get_data()

        report_lines = []

        totals = {
            'sale_qty': 0.0,
            'doc_qty': 0.0,
            'base_qty': 0.0,
            'net_amount_mmk': 0.0,
            'discount_mmk': 0.0,
            'tax_mmk': 0.0,
            'total_mmk': 0.0,
            'net_amount': 0.0,
            'discount': 0.0,
            'tax': 0.0,
            'total': 0.0,
        }

        def to_float(value):
            try:
                if value in (None, '', False):
                    return 0.0
                return float(value)
            except (TypeError, ValueError):
                return 0.0

        def format_amount(value):
            value = to_float(value)
            return f'({abs(value):,.2f})' if value < 0 else f'{value:,.2f}'

        def format_quantity(value):
            value = to_float(value)
            return f'({abs(value):,.5f})' if value < 0 else f'{value:,.5f}'

        for record in records:

            # ---------------------------------------------------------
            # Calculate Diameter
            # ---------------------------------------------------------
            diameter = ''

            if record.get('product_id'):
                product = self.env['product.product'].browse(
                    record['product_id']
                )

                formula_type = (
                        record.get('formula_type')
                        or product.formula_type
                )

                if formula_type in ('type_1', 'type_2'):
                    diameter = record.get('density') or ''

                elif formula_type == 'ton_to_nos':
                    if product.allow_uom_ids and len(product.allow_uom_ids) > 1:
                        diameter = (
                                product.allow_uom_ids[1].ratio or ''
                        )
                    else:
                        diameter = ''

            # ---------------------------------------------------------
            # Product Dimensions
            # ---------------------------------------------------------
            density = to_float(record.get('density'))
            thickness = to_float(record.get('thickness'))
            width = to_float(record.get('width'))
            length = to_float(record.get('length'))

            # ---------------------------------------------------------
            # Quantity and UOM
            # ---------------------------------------------------------

            # Refund quantities must reduce the report totals.
            amount_sign = -1.0 if record.get('move_type') == 'out_refund' else 1.0
            sale_qty = amount_sign * to_float(record.get('sale_qty'))

            doc_qty = amount_sign * to_float(record.get('doc_quantity'))

            base_qty = amount_sign * to_float(record.get('base_quantity'))

            # ---------------------------------------------------------
            # Amounts in MMK
            # ---------------------------------------------------------
            net_amount_mmk = amount_sign * to_float(
                record.get('net_amount_mmk')
            )
            discount_mmk = amount_sign * to_float(
                record.get('discount_amount_mmk')
            )
            tax_mmk = amount_sign * to_float(
                record.get('commercial_tax_mmk')
            )
            total_mmk = amount_sign * to_float(
                record.get('total_amount_mmk')
            )

            # ---------------------------------------------------------
            # Document Currency Amounts
            # ---------------------------------------------------------
            net_amount = amount_sign * to_float(record.get('net_amount'))
            discount = amount_sign * to_float(record.get('discount_amount'))
            tax = amount_sign * to_float(record.get('commercial_tax'))
            total = amount_sign * to_float(record.get('total_amount'))

            # ---------------------------------------------------------
            # Report Line
            # ---------------------------------------------------------
            line = {
                'creation_date': record.get('creation_date', ''),
                'invoice_date': record.get('invoice_date', ''),
                'plant': record.get('plant', ''),
                'sale_order_type': record.get('sale_order_type', ''),
                'sale_team': record.get('sale_team', ''),
                'customer_type': record.get('customer_type', ''),
                'industry': record.get('industry', ''),
                'region': record.get('region', ''),
                'document_currency': record.get('document_currency', ''),
                'customer_code': record.get('customer_code', ''),
                'customer_name': record.get('customer_name', ''),
                'payment_term_description': record.get(
                    'payment_term_description', ''
                ),
                'invoice_no': record.get('invoice_no', ''),
                'sales_order': record.get('sales_order', ''),
                'delivery_no': record.get('delivery_no', ''),
                'sales_person': record.get('sales_person', ''),
                'material_group': record.get('material_group', ''),
                'material_code': record.get('material_code', ''),
                'material_description': record.get(
                    'material_description', ''
                ),
                'grading': record.get('grading', ''),

                # Product Dimensions
                'diameter': diameter,
                'density': density,
                'thickness': thickness,
                'width': width,
                'length': length,

                # -----------------------------------------------------
                # Quantity and UOM Mapping
                # -----------------------------------------------------

                # Sales QTY
                'sale_qty': sale_qty,

                # Sales UOM
                'sale_uom_id': record.get('sale_uom_id', ''),

                # DOC Qty
                'doc_quantity': doc_qty,

                # DOC UOM
                'product_uom': record.get('product_uom', ''),

                # Base Quantity
                'base_quantity': base_qty,

                # Base UOM
                'base_uom_name': record.get('base_uom_name', ''),

                # -----------------------------------------------------
                # Financial Fields
                # -----------------------------------------------------
                'sales_unit_price': amount_sign * to_float(
                    record.get('sales_unit_price')
                ),

                'net_amount_mmk': net_amount_mmk,
                'discount_amount_mmk': discount_mmk,
                'commercial_tax_mmk': tax_mmk,
                'total_amount_mmk': total_mmk,

                'local_currency': record.get('local_currency', ''),

                'net_amount': net_amount,
                'discount_amount': discount,
                'commercial_tax': tax,
                'total_amount': total,

                'exchange_rate': to_float(
                    record.get('exchange_rate')
                ),

                # -----------------------------------------------------
                # Other Fields
                # -----------------------------------------------------
                'form_header': record.get('form_header', ''),
                'approved_by': record.get('approved_by', ''),
                'accounting_document_status': record.get(
                    'accounting_document_status', ''
                ),
                'status': record.get('status', ''),
                'status_description': record.get(
                    'status_description', ''
                ),
                'created_by': record.get('created_by', ''),
                'cust_reference': record.get('cust_reference', ''),

                # IDs
                'company_id': record.get('company_id'),
                'employee_id': record.get('employee_id'),
                'customer_id': record.get('customer_id'),
                'sale_team_id': record.get('sale_team_id'),
                'customer_type_id': record.get('customer_type_id'),
                'region_id': record.get('region_id'),
                'product_id': record.get('product_id'),
                'category_id': record.get('category_id'),
                'group_id': record.get('group_id'),
                'sub_category_id': record.get('sub_category_id'),
                'formula_type': record.get('formula_type', ''),
            }

            for field_name in (
                    'sales_unit_price', 'net_amount_mmk', 'discount_amount_mmk',
                    'commercial_tax_mmk', 'total_amount_mmk', 'net_amount',
                    'discount_amount', 'commercial_tax', 'total_amount'):
                line[f'{field_name}_display'] = format_amount(line[field_name])

            for field_name in ('sale_qty', 'doc_quantity', 'base_quantity'):
                line[f'{field_name}_display'] = format_quantity(line[field_name])

            report_lines.append(line)

            # ---------------------------------------------------------
            # Calculate Totals
            # ---------------------------------------------------------

            totals['sale_qty'] += sale_qty
            totals['doc_qty'] += doc_qty
            totals['base_qty'] += base_qty

            totals['net_amount_mmk'] += net_amount_mmk
            totals['discount_mmk'] += discount_mmk
            totals['tax_mmk'] += tax_mmk
            totals['total_mmk'] += total_mmk

            totals['net_amount'] += net_amount
            totals['discount'] += discount
            totals['tax'] += tax
            totals['total'] += total

        totals_display = {
            field_name: format_amount(totals[field_name])
            for field_name in (
                'net_amount_mmk', 'discount_mmk', 'tax_mmk', 'total_mmk',
                'net_amount', 'discount', 'tax', 'total')
        }
        totals_display.update({
            field_name: format_quantity(totals[total_name])
            for field_name, total_name in (
                ('sale_qty', 'sale_qty'),
                ('doc_quantity', 'doc_qty'),
                ('base_quantity', 'base_qty'),
            )
        })

        return {
            'report_lines': report_lines,
            'report_count': len(report_lines),
            'totals': totals,
            'totals_display': totals_display,
        }

    def get_xlsx(self, response):
        report_data = self._prepare_report_data()
        records = report_data['report_lines']
        totals = report_data['totals']

        excel = BytesIO()
        workbook = xlsxwriter.Workbook(excel, {'in_memory': True})
        sheet = workbook.add_worksheet('Sales Invoice Report by Items')

        # ---------------------------------------------------------
        # Styles
        # ---------------------------------------------------------
        title_style = workbook.add_format({
            'font_name': 'Arial',
            'font_size': 16,
            'valign': 'vcenter',
            'align': 'center',
            'bold': True,
            'bg_color': '#4472C4',
            'font_color': 'white',
        })

        company_style = workbook.add_format({
            'font_name': 'Arial',
            'font_size': 12,
            'valign': 'vcenter',
            'align': 'center',
            'bold': True,
        })

        header_style_gray = workbook.add_format({
            'font_name': 'Arial', 'font_size': 10, 'bold': True,
            'valign': 'vcenter', 'align': 'left', 'border': 1,
            'bg_color': '#d3d3d3',
        })

        serial_no_style = workbook.add_format({
            'font_name': 'Arial', 'font_size': 9,
            'valign': 'vcenter', 'align': 'center', 'border': 1,
        })

        header_style = workbook.add_format({
            'font_name': 'Arial',
            'font_size': 9,
            'bold': True,
            'valign': 'vcenter',
            'align': 'center',
            'border': 1,
            'bg_color': '#D9E1F2',
            'text_wrap': True,
        })

        cell_style = workbook.add_format({
            'font_name': 'Arial',
            'font_size': 9,
            'valign': 'vcenter',
            'border': 1,
        })

        cell_center_style = workbook.add_format({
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
            'num_format': '#,##0.00;(#,##0.00)',
        })

        qty_style = workbook.add_format({
            'font_name': 'Arial',
            'font_size': 9,
            'valign': 'vcenter',
            'align': 'right',
            'border': 1,
            'num_format': '#,##0.00000;(#,##0.00000)',
        })

        # ---------------------------------------------------------
        # Company and title
        # ---------------------------------------------------------
        y_offset = 0

        sheet.merge_range(
            y_offset, 0, y_offset, 48,
            self.company_id.name or 'Mottama Trading Co.,Ltd',
            company_style
        )

        y_offset += 2

        sheet.merge_range(
            y_offset, 0, y_offset, 48,
            'Sales Invoice Report by Items',
            title_style
        )

        y_offset += 2
        sheet.write(y_offset, 0, 'Date From:', header_style_gray)
        sheet.write(y_offset, 1, self.date_from.strftime('%d/%m/%Y') if self.date_from else '', serial_no_style)
        y_offset += 1
        sheet.write(y_offset, 0, 'Date To:', header_style_gray)
        sheet.write(y_offset, 1, self.date_to.strftime('%d/%m/%Y') if self.date_to else '', serial_no_style)
        y_offset += 2

        # ---------------------------------------------------------
        # Headers
        # ---------------------------------------------------------
        headers = [
            'Creation Date', 'Invoice Date', 'Plant', 'Sale Order Type',
            'Sale Team', 'Customer Type', 'Industry', 'Region',
            'Document Currency', 'Customer Code', 'Customer Name',
            'Payment Term Description', 'Invoice No', 'Sales Ord.',
            'Delivery No.', 'Sales Person', 'Materials Group',
            'Material Code', 'Material Description', 'GRADING',
            'Diameter', 'DENSITY', 'THICKNESS', 'WIDTH', 'LENGTH',
            'Sales QTY', 'Sales UOMs', 'DOC Qty', 'DOC UOM',
            'Base Quantity', 'Base UOM',
            'Sales Unit Price', 'Net Amount MMK',
            'Discount Amount MMK', 'Commercial Tax MMK',
            'Total Amount MMK', 'Local Currency', 'Net Amount',
            'Discount Amount', 'Commercial Tax',
            'Total Amount', 'Exchange Rate', 'Form Header',
            'Approved by', 'Accounting Document Status', 'Status',
            'Status Description', 'Created By', 'Cust.Reference'
        ]

        for col, header in enumerate(headers):
            sheet.write(y_offset, col, header, header_style)

        header_row = y_offset

        # ---------------------------------------------------------
        # Write data
        # ---------------------------------------------------------
        for record in records:
            y_offset += 1

            data = [
                (record.get('creation_date', ''), cell_center_style),
                (record.get('invoice_date', ''), cell_center_style),
                (record.get('plant', ''), cell_style),
                (record.get('sale_order_type', ''), cell_style),
                (record.get('sale_team', ''), cell_style),
                (record.get('customer_type', ''), cell_style),
                (record.get('industry', ''), cell_style),
                (record.get('region', ''), cell_style),
                (record.get('document_currency', ''), cell_center_style),
                (record.get('customer_code', ''), cell_style),
                (record.get('customer_name', ''), cell_style),
                (record.get('payment_term_description', ''), cell_style),
                (record.get('invoice_no', ''), cell_style),
                (record.get('sales_order', ''), cell_style),
                (record.get('delivery_no', ''), cell_style),
                (record.get('sales_person', ''), cell_style),
                (record.get('material_group', ''), cell_style),
                (record.get('material_code', ''), cell_style),
                (record.get('material_description', ''), cell_style),
                (record.get('grading', ''), cell_style),
                (record.get('diameter', ''), cell_style),
                (record.get('density', ''), cell_style),
                (record.get('thickness', ''), cell_style),
                (record.get('width', ''), cell_style),
                (record.get('length', ''), cell_style),

                # ---------------------------------------------------------
                # Quantity and UOM
                # ---------------------------------------------------------

                # Sales QTY
                (record.get('sale_qty', 0.0), qty_style),

                # Sales UOMs
                (record.get('sale_uom_id', ''), cell_center_style),

                # DOC Qty
                (record.get('doc_quantity', 0.0), qty_style),

                # DOC UOM
                (record.get('product_uom', ''), cell_center_style),

                # Base Quantity
                (record.get('base_quantity', 0.0), qty_style),

                # Base UOM
                (record.get('base_uom_name', ''), cell_center_style),

                # ---------------------------------------------------------
                # Financial Fields
                # ---------------------------------------------------------
                (record.get('sales_unit_price', 0.0), number_style),
                (record.get('net_amount_mmk', 0.0), number_style),
                (record.get('discount_amount_mmk', 0.0), number_style),
                (record.get('commercial_tax_mmk', 0.0), number_style),
                (record.get('total_amount_mmk', 0.0), number_style),
                (record.get('local_currency', ''), cell_center_style),
                (record.get('net_amount', 0.0), number_style),
                (record.get('discount_amount', 0.0), number_style),
                (record.get('commercial_tax', 0.0), number_style),
                (record.get('total_amount', 0.0), number_style),
                (record.get('exchange_rate', 1.0), number_style),
                (record.get('form_header', ''), cell_style),
                (record.get('approved_by', ''), cell_style),
                (record.get('accounting_document_status', ''), cell_style),
                (record.get('status', ''), cell_center_style),
                (record.get('status_description', ''), cell_style),
                (record.get('created_by', ''), cell_style),
                (record.get('cust_reference', ''), cell_style),
            ]

            for col, (value, style) in enumerate(data):
                if value is None or value is False:
                    value = ''
                sheet.write(y_offset, col, value, style)

            # ---------------------------------------------------------
            # Totals
            # ---------------------------------------------------------
        y_offset += 1

        total_qty_style = workbook.add_format({
            'font_name': 'Arial',
            'font_size': 9,
            'bold': True,
            'valign': 'vcenter',
            'align': 'right',
            'border': 1,
            'bg_color': '#E7E6E6',
            'num_format': '#,##0.00000;(#,##0.00000)',
        })

        total_number_style = workbook.add_format({
            'font_name': 'Arial',
            'font_size': 9,
            'bold': True,
            'valign': 'vcenter',
            'align': 'right',
            'border': 1,
            'bg_color': '#E7E6E6',
            'num_format': '#,##0.00;(#,##0.00)',
        })

        total_label_style = workbook.add_format({
            'font_name': 'Arial',
            'font_size': 9,
            'bold': True,
            'valign': 'vcenter',
            'align': 'center',
            'border': 1,
            'bg_color': '#E7E6E6',
        })

        # Total label: columns 0-24
        sheet.merge_range(
            y_offset, 0, y_offset, 24,
            'Total',
            total_label_style
        )

        # ---------------------------------------------------------
        # Quantity Totals (columns 25-30)
        # ---------------------------------------------------------

        sheet.write(y_offset, 25, totals['sale_qty'], total_qty_style)
        sheet.write(y_offset, 26, '', total_label_style)

        sheet.write(y_offset, 27, totals['doc_qty'], total_qty_style)
        sheet.write(y_offset, 28, '', total_label_style)

        sheet.write(y_offset, 29, totals['base_qty'], total_qty_style)
        sheet.write(y_offset, 30, '', total_label_style)

        # ---------------------------------------------------------
        # Financial Totals - MMK (columns 31-35)
        # ---------------------------------------------------------

        sheet.write(y_offset, 31, '', total_label_style)

        sheet.write(y_offset, 32, totals['net_amount_mmk'], total_number_style)
        sheet.write(y_offset, 33, totals['discount_mmk'], total_number_style)
        sheet.write(y_offset, 34, totals['tax_mmk'], total_number_style)
        sheet.write(y_offset, 35, totals['total_mmk'], total_number_style)

        # ---------------------------------------------------------
        # Local Currency (column 36)
        # ---------------------------------------------------------

        sheet.write(y_offset, 36, '', total_label_style)

        # ---------------------------------------------------------
        # Document Currency Totals (columns 37-40)
        # ---------------------------------------------------------

        sheet.write(y_offset, 37, totals['net_amount'], total_number_style)
        sheet.write(y_offset, 38, totals['discount'], total_number_style)
        sheet.write(y_offset, 39, totals['tax'], total_number_style)
        sheet.write(y_offset, 40, totals['total'], total_number_style)

        # ---------------------------------------------------------
        # Remaining Columns (41-48)
        # ---------------------------------------------------------

        for col in range(41, 49):
            sheet.write(y_offset, col, '', total_label_style)

        # ---------------------------------------------------------
        # Column widths
        # ---------------------------------------------------------
        widths = [
            12, 12, 15, 15, 15, 15, 20, 20, 10, 12,
            30, 20, 15, 15, 15, 15, 20, 15, 40, 12,
            12, 12, 12, 12, 12,

            # Sales QTY, Sales UOM
            12, 12,

            # DOC Qty, DOC UOM
            12, 12,

            # Base Quantity, Base UOM
            12, 12,

            # Financial columns
            12, 14, 14, 14, 14, 14,
            10, 14, 14, 14, 14, 14,

            # Exchange Rate
            14,

            # Form Header
            80,

            # Approved by
            40,

            # Accounting Document Status
            25,

            # Status
            15,

            # Status Description
            20,

            # Created By
            20,

            # Cust.Reference
            30,
        ]

        for col, width in enumerate(widths):
            sheet.set_column(col, col, width)

        # Freeze header
        sheet.freeze_panes(header_row + 1, 0)

        workbook.close()
        excel.seek(0)

        response.stream.write(excel.read())
        excel.close()
