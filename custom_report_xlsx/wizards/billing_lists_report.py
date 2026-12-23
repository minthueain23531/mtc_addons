import xlsxwriter
from odoo import api, models, fields, _
from odoo.exceptions import UserError
from io import BytesIO
import base64

class BillingListView(models.TransientModel):
    _name = "billing.list.view"
    _description = "Billing List View"
    _order = "date desc, invoice_no"

    report_id = fields.Many2one(comodel_name="billing.list.report", ondelete="cascade")
    date = fields.Char(string="Date")
    invoice_no = fields.Char(string="Invoice No")
    sale_order = fields.Char(string="Sale Order")
    sale_team = fields.Char(string="Sale Team")
    currency = fields.Char(string="Currency")
    customer_code = fields.Char(string="Customer Code")
    payment_term = fields.Char(string="Payment Term")
    customer_name = fields.Char(string="Customer Name")
    sale_person_name = fields.Char(string="Sale Person Name")
    net_amount_doc = fields.Float(string="Net Doc", digits=(16, 2))
    net_amount_local = fields.Float(string="Net Local", digits=(16, 2))
    discount_doc = fields.Float(string="Discount Doc", digits=(16, 2))
    discount_local = fields.Float(string="Discount Local", digits=(16, 2))
    tax_doc = fields.Float(string="Tax Doc", digits=(16, 2))
    tax_local = fields.Float(string="Tax Local", digits=(16, 2))
    net_total_doc = fields.Float(string="Net Total Doc", digits=(16, 2))
    net_total_local = fields.Float(string="Net Total Local", digits=(16, 2))
    invoice_id = fields.Many2one(comodel_name="account.move", string="Invoice")
    move_type = fields.Char(string="Move Type")

class BillingListReport(models.TransientModel):
    _name = 'billing.list.report'
    _description = 'Billing List Report'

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

    invoice_state = fields.Selection([
        ('draft', 'Draft'),
        ('posted', 'Posted'),
        ('cancel', 'Cancelled'),
    ], string='Invoice State')
    view_ids = fields.One2many("billing.list.view", "report_id", string="Billing List Lines", )

    def _compute_results(self):
        self.ensure_one()
        self.view_ids.unlink()
        data = self.get_data()
        lines = []
        for d in data:
            lines.append((0, 0, {
                "date": d.get("date"),
                "invoice_no": d.get("invoice_no"),
                "sale_order": d.get("sale_order"),
                "sale_team": d.get("sale_team"),
                "currency": d.get("currency"),
                "customer_code": d.get("customer_code"),
                "payment_term": d.get("payment_term"),
                "customer_name": d.get("customer_name"),
                "sale_person_name": d.get("sale_person_name"),
                "net_amount_doc": d.get("net_amount_doc", 0.0),
                "net_amount_local": d.get("net_amount_local", 0.0),
                "discount_doc": d.get("discount_doc", 0.0),
                "discount_local": d.get("discount_local", 0.0),
                "tax_doc": d.get("tax_doc", 0.0),
                "tax_local": d.get("tax_local", 0.0),
                "net_total_doc": d.get("net_total_doc", 0.0),
                "net_total_local": d.get("net_total_local", 0.0),
                "invoice_id": d.get("invoice_id"),
                "move_type": d.get("move_type"),
            }))
        self.write({"view_ids": lines})

    def button_export_html(self):
        self.ensure_one()
        self._compute_results()
        action = self.env.ref("custom_report_xlsx.action_report_billing_lists_report_html").read()[0]
        action["context"] = {
            "active_id": self.id,
            "active_ids": self.ids,
            "active_model": self._name,
        }
        return action

    def _get_html(self):
        self.ensure_one()
        self._compute_results()
        html = self.env["ir.qweb"]._render(
            "custom_report_xlsx.report_billing_list_report_html",
            {"o": self}
        )
        return {"html": html}

    @api.model
    def get_html(self, given_context=None):
        ctx = given_context or {}
        active_id = (
                ctx.get("active_id")
                or self.env.context.get("active_id")
                or (self.ids[0] if self.ids else None)
        )
        if not active_id:
            return {"html": ""}
        report = self.browse(int(active_id))
        if not report.exists():
            return {"html": ""}
        return report._get_html()

    @api.constrains('date_from', 'date_to')
    def _check_dates(self):
        for record in self:
            if record.date_from and record.date_to:
                if record.date_from > record.date_to:
                    raise UserError(_('Date From cannot be later than Date To.'))

    def print_report(self, active_id=None, report_type="xlsx"):
        if isinstance(active_id, str) and active_id in ("xlsx"):
            report_type = active_id
            active_id = None
        target_id = (
            active_id
            or self._context.get("active_id")
            or (self._context.get("active_ids") or [False])[0]
            or (self.ids[0] if self.ids else None)
        )
        if not target_id:
            raise UserError(_("No active report wizard found to print."))
        try:
            target_id = int(target_id)
        except (TypeError, ValueError):
            raise UserError(_("The Billing List report ID is invalid."))
        record = self.browse(target_id).exists()
        if not record:
            raise UserError(_("The Billing List report no longer exists."))
        record.ensure_one()
        return {
            "type": "ir.actions.client",
            "tag": "billing_lists_report_backend",
            "params": {"active_id": record.id, "download": True},
            "context": {
                "active_id": record.id,
                "active_model": self._name,
            },
        }

    @api.model
    def get_xlsx_data(self, active_id=None):
        target_id = active_id or self.env.context.get("active_id")
        if not target_id:
            raise UserError(_("No active report wizard found to print."))
        record = self.browse(int(target_id)).exists()
        if not record:
            raise UserError(_("The Billing List report no longer exists."))
        record.ensure_one()
        if record.create_uid != self.env.user:
            raise UserError(_("You can only export a Billing List report you created."))
        return record.get_xlsx()

    def get_data(self):
        condition_str = " WHERE 1=1 "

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

        if self.invoice_state:
            condition_str += " AND am.state = '{}'".format(self.invoice_state)

        query = """
            SELECT
                TO_CHAR(am.invoice_date, 'DD/MM/YYYY') AS date,
                am.name AS invoice_no,
                apt.name->>'en_US' AS payment_term,
                so_rel.sale_orders AS sale_order,
                ct.name->>'en_US' AS sale_team,
                rc.name AS currency,
                partner.code AS customer_code,
                partner.name AS customer_name,
                he.name AS sale_person_name,
                am.amount_untaxed AS net_amount_doc,
                am.amount_untaxed_signed AS net_amount_local,
                am.total_discount AS discount_doc,
                am.total_discount * am.exchange_rate AS discount_local,
                am.amount_tax AS tax_doc,
                am.amount_tax_signed AS tax_local,
                am.amount_total AS net_total_doc,
                am.amount_total_signed AS net_total_local,
                am.id AS invoice_id,
                am.state AS invoice_state,
                am.move_type AS move_type
            FROM account_move am
            LEFT JOIN account_payment_term apt ON apt.id = am.invoice_payment_term_id
                LEFT JOIN (
    SELECT 
        aml.move_id,
        STRING_AGG(DISTINCT so.name, ', ') AS sale_orders
    FROM account_move_line aml
                LEFT JOIN sale_order_line_invoice_rel solr 
                    ON solr.invoice_line_id = aml.id
                LEFT JOIN sale_order_line sol 
                    ON sol.id = solr.order_line_id
                LEFT JOIN sale_order so 
                    ON so.id = sol.order_id
                GROUP BY aml.move_id
            ) so_rel ON so_rel.move_id = am.id
                LEFT JOIN hr_employee he ON he.id = am.employee_id
                INNER JOIN res_partner partner ON partner.id = am.partner_id
                LEFT JOIN res_currency rc ON rc.id = am.currency_id
                LEFT JOIN crm_team ct ON ct.id = am.team_id
            """ + condition_str + """
            AND am.move_type IN ('out_invoice', 'out_refund')
            AND am.state IN ('posted')
            ORDER BY am.invoice_date DESC, am.name
        """

        self.env.cr.execute(query)
        records = self.env.cr.dictfetchall()

        if not records:
            raise UserError(_('There is no data available for the selected criteria.'))

        return records

    def get_xlsx(self, response=None):
        records = self.get_data()
        excel = BytesIO()
        workbook = xlsxwriter.Workbook(excel, {'in_memory': True})
        sheet = workbook.add_worksheet('Billing List')

        # Define styles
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

        header_style = workbook.add_format({
            'font_name': 'Arial',
            'font_size': 10,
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
            'align': 'right',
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
            'num_format': '#,##0.00'
        })

        # Write company name
        y_offset = 0
        sheet.merge_range(
            y_offset, 0, y_offset, 16,
            'Mottama Trading Co.,Ltd',
            company_style
        )
        y_offset += 1

        # Write title
        sheet.merge_range(y_offset, 0, y_offset, 15, 'Billing List', title_style)
        y_offset += 2

        # Write filter information
        filter_header = workbook.add_format({
            'font_name': 'Arial',
            'font_size': 9,
            'bold': True,
            'valign': 'vcenter',
            'bg_color': '#E7E6E6',
        })
        filter_value = workbook.add_format({
            'font_name': 'Arial',
            'font_size': 9,
            'valign': 'vcenter',
        })

        sheet.write(y_offset, 0, 'Date From:', filter_header)
        sheet.write(y_offset, 1, self.date_from.strftime("%d/%m/%Y") if self.date_from else '', filter_value)
        sheet.write(y_offset, 3, 'Date To:', filter_header)
        sheet.write(y_offset, 4, self.date_to.strftime("%d/%m/%Y") if self.date_to else '', filter_value)
        y_offset += 1

        if self.customer_ids:
            sheet.write(y_offset, 0, 'Customers:', filter_header)
            customer_names = ', '.join(self.customer_ids.mapped('name'))
            sheet.write(y_offset, 1, customer_names, filter_value)
            y_offset += 1

        # Table headers
        sheet.merge_range(y_offset, 0, y_offset + 1, 0, "Date", header_style)
        sheet.merge_range(y_offset, 1, y_offset + 1, 1, "Invoice No", header_style)
        sheet.merge_range(y_offset, 2, y_offset + 1, 2, "Sale Order", header_style)
        sheet.merge_range(y_offset, 3, y_offset + 1, 3, "Sale Team", header_style)
        sheet.merge_range(y_offset, 4, y_offset + 1, 4, "Currency", header_style)
        sheet.merge_range(y_offset, 5, y_offset + 1, 5, "Customer Code", header_style)
        sheet.merge_range(y_offset, 6, y_offset + 1, 6, "Payment Term", header_style)
        sheet.merge_range(y_offset, 7, y_offset + 1, 7, "Customer Name", header_style)
        sheet.merge_range(y_offset, 8, y_offset + 1, 8, "Sale Person Name", header_style)
        sheet.merge_range(y_offset, 9, y_offset, 10, "Net Amount", header_style)
        sheet.merge_range(y_offset, 11, y_offset, 12, "Discount", header_style)
        sheet.merge_range(y_offset, 13, y_offset, 14, "Tax", header_style)
        sheet.merge_range(y_offset, 15, y_offset, 16, "Net Total", header_style)
        y_offset += 1

        for c in range(9):
            sheet.write(y_offset, c, "", header_style)
        sheet.write(y_offset, 9, "Doc Amount", header_style)
        sheet.write(y_offset, 10, "Local Amount", header_style)
        sheet.write(y_offset, 11, "Doc Amount", header_style)
        sheet.write(y_offset, 12, "Local Amount", header_style)
        sheet.write(y_offset, 13, "Doc Amount", header_style)
        sheet.write(y_offset, 14, "Local Amount", header_style)
        sheet.write(y_offset, 15, "Doc Amount", header_style)
        sheet.write(y_offset, 16, "Local Amount", header_style)
        header_row = y_offset

        # Initialize totals
        total_net_amount_doc = 0.0
        total_net_amount_local = 0.0
        total_discount_doc = 0.0
        total_discount_local = 0.0
        total_tax_doc = 0.0
        total_tax_local = 0.0
        total_net_total_doc = 0.0
        total_net_total_local = 0.0

        # Write data rows
        for record in records:
            y_offset += 1
            col = 0
            is_refund = record.get('move_type') == 'out_refund'

            sheet.write(y_offset, col, record.get('date', ''), cell_center_style)
            col += 1
            sheet.write(y_offset, col, record.get('invoice_no', ''), cell_style)
            col += 1
            sheet.write(y_offset, col, record.get('sale_order', ''), cell_style)
            col += 1
            sheet.write(y_offset, col, record.get('sale_team', ''), cell_style)
            col += 1
            sheet.write(y_offset, col, record.get('currency', ''), cell_center_style)
            col += 1
            sheet.write(y_offset, col, record.get('customer_code', ''), cell_style)
            col += 1
            sheet.write(y_offset, col, record.get('payment_term', ''), cell_style)
            col += 1
            sheet.write(y_offset, col, record.get('customer_name', ''), cell_style)
            col += 1
            sheet.write(y_offset, col, record.get('sale_person_name', ''), cell_style)
            col += 1

            # Get values
            net_amount_doc = abs(record.get('net_amount_doc', 0.0) or 0.0)
            net_amount_local = abs(record.get('net_amount_local', 0.0) or 0.0)
            discount_doc = abs(record.get('discount_doc', 0.0) or 0.0)
            discount_local = abs(record.get('discount_local', 0.0) or 0.0)
            tax_doc = abs(record.get('tax_doc', 0.0) or 0.0)
            tax_local = abs(record.get('tax_local', 0.0) or 0.0)
            net_total_doc = abs(record.get('net_total_doc', 0.0) or 0.0)
            net_total_local = abs(record.get('net_total_local', 0.0) or 0.0)

            # Write amounts with parentheses for credit notes
            if is_refund:
                # Net Amount
                sheet.write(y_offset, col, f'({net_amount_doc:,.2f})', cell_style)
                col += 1
                sheet.write(y_offset, col, f'({net_amount_local:,.2f})', cell_style)
                col += 1
                # Discount
                sheet.write(y_offset, col, f'({discount_doc:,.2f})', cell_style)
                col += 1
                sheet.write(y_offset, col, f'({discount_local:,.2f})', cell_style)
                col += 1
                # Tax
                sheet.write(y_offset, col, f'({tax_doc:,.2f})', cell_style)
                col += 1
                sheet.write(y_offset, col, f'({tax_local:,.2f})', cell_style)
                col += 1
                # Net Total
                sheet.write(y_offset, col, f'({net_total_doc:,.2f})', cell_style)
                col += 1
                sheet.write(y_offset, col, f'({net_total_local:,.2f})', cell_style)

                # Subtract from totals for credit notes
                # total_net_amount_doc -= net_amount_doc
                total_net_amount_local -= net_amount_local
                # total_discount_doc -= discount_doc
                total_discount_local -= discount_local
                # total_tax_doc -= tax_doc
                total_tax_local -= tax_local
                # total_net_total_doc -= net_total_doc
                total_net_total_local -= net_total_local
            else:
                # Net Amount
                sheet.write(y_offset, col, net_amount_doc, number_style)
                col += 1
                sheet.write(y_offset, col, net_amount_local, number_style)
                col += 1
                # Discount
                sheet.write(y_offset, col, discount_doc, number_style)
                col += 1
                sheet.write(y_offset, col, discount_local, number_style)
                col += 1
                # Tax
                sheet.write(y_offset, col, tax_doc, number_style)
                col += 1
                sheet.write(y_offset, col, tax_local, number_style)
                col += 1
                # Net Total
                sheet.write(y_offset, col, net_total_doc, number_style)
                col += 1
                sheet.write(y_offset, col, net_total_local, number_style)

                # Add to totals for invoices
                # total_net_amount_doc += net_amount_doc
                total_net_amount_local += net_amount_local
                # total_discount_doc += discount_doc
                total_discount_local += discount_local
                # total_tax_doc += tax_doc
                total_tax_local += tax_local
                # total_net_total_doc += net_total_doc
                total_net_total_local += net_total_local

        # Write total row
        y_offset += 1
        total_style = workbook.add_format({
            'font_name': 'Arial',
            'font_size': 9,
            'bold': True,
            'valign': 'vcenter',
            'align': 'right',
            'border': 1,
            'bg_color': '#E7E6E6',
            'num_format': '#,##0.00'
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

        sheet.merge_range(y_offset, 0, y_offset, 8, 'TOTAL', total_label_style)
        sheet.write(y_offset, 9, '', total_style)
        sheet.write(y_offset, 10, total_net_amount_local, total_style)
        sheet.write(y_offset, 11, '', total_style)
        sheet.write(y_offset, 12, total_discount_local, total_style)
        sheet.write(y_offset, 13, '', total_style)
        sheet.write(y_offset, 14, total_tax_local, total_style)
        sheet.write(y_offset, 15, '', total_style)
        sheet.write(y_offset, 16, total_net_total_local, total_style)

        # Set column widths
        sheet.set_column(0, 0, 12)  # Date
        sheet.set_column(1, 1, 18)  # Invoice No
        sheet.set_column(2, 2, 18)  # Sale Order
        sheet.set_column(3, 3, 15)  # Sale Team
        sheet.set_column(4, 4, 10)  # Currency
        sheet.set_column(5, 5, 15)  # Customer Code
        sheet.set_column(6, 6, 15)  # payment terms
        sheet.set_column(7, 7, 30)  # Customer Name
        sheet.set_column(8, 8, 20)  # Sale Person Name
        sheet.set_column(9, 16, 15)  # Amount columns

        # Freeze header row
        sheet.freeze_panes(header_row + 1, 0)

        workbook.close()
        excel.seek(0)
        content = excel.read()
        excel.close()
        if response:
            response.stream.write(content)
            return True
        return base64.b64encode(content).decode('ascii')
