from odoo import models
from odoo.tools import SQL


GL_DETAIL_COLUMNS = (
    'custom_entry_number',
    'custom_product_code',
    'custom_product_description',
    'custom_order_number',
    'custom_picking_number',
)


class AccountGeneralLedgerReportHandler(models.AbstractModel):
    _inherit = 'account.general.ledger.report.handler'

    def _get_aml_values(self, report, options, expanded_account_ids, offset=0, limit=None):
        values, has_more = super()._get_aml_values(
            report, options, expanded_account_ids, offset=offset, limit=limit,
        )
        if not any(column['expression_label'] in GL_DETAIL_COLUMNS for column in options['columns']):
            return values, has_more

        aml_ids = {aml_id for lines in values.values() for aml_id, _date in lines}
        if not aml_ids:
            return values, has_more

        # Work only with AMLs selected by the standard report. This bounds all
        # joins and aggregations to the expanded or paginated report lines.
        landed_cost_model = self.env['stock.landed.cost']
        has_landed_cost_vendor_bill = bool(
            'account_move_id' in landed_cost_model._fields
            and 'vendor_bill_id' in landed_cost_model._fields
        )
        order_number = SQL("COALESCE(po.name, bill_pos.names)")
        bill_ref_po_join = SQL()
        ref_po_field = self.env['account.move']._fields.get('ref_po_id')
        has_bill_ref_po = bool(
            ref_po_field and ref_po_field.type == 'many2one'
            and ref_po_field.comodel_name == 'purchase.order'
        )
        if has_bill_ref_po:
            # A Bill-level PO applies to every journal item, including payable
            # lines that have no purchase_line_id of their own.
            bill_ref_po_join = SQL("""
                LEFT JOIN purchase_order bill_ref_po ON bill_ref_po.id = move.ref_po_id
            """)
            order_number = SQL("COALESCE(bill_ref_po.name, po.name, bill_pos.names)")

        # A landed-cost journal entry has no purchase line of its own. Its
        # Vendor Bill is therefore the authoritative source for the PO and
        # GRN values shown in the General Ledger.
        landed_cost_selected_bills = landed_cost_join = SQL()
        landed_cost_bill_pos_join = landed_cost_ref_po_join = SQL()
        landed_cost_packing_join = SQL()
        if has_landed_cost_vendor_bill:
            landed_cost_selected_bills = SQL("""
                UNION
                SELECT DISTINCT landed_cost.vendor_bill_id
                  FROM account_move_line detail
                  JOIN stock_landed_cost landed_cost ON landed_cost.account_move_id = detail.move_id
                 WHERE detail.id IN %(aml_ids)s
                   AND landed_cost.vendor_bill_id IS NOT NULL
            """, aml_ids=tuple(aml_ids))
            landed_cost_join = SQL("""
                LEFT JOIN stock_landed_cost landed_cost ON landed_cost.account_move_id = move.id
                LEFT JOIN account_move landed_cost_bill ON landed_cost_bill.id = landed_cost.vendor_bill_id
            """)
            landed_cost_bill_pos_join = SQL("""
                LEFT JOIN bill_pos landed_cost_bill_pos
                  ON landed_cost_bill_pos.move_id = landed_cost_bill.id
            """)
            landed_cost_order_number = SQL("COALESCE(landed_cost_bill_pos.names)")
            if has_bill_ref_po:
                landed_cost_ref_po_join = SQL("""
                    LEFT JOIN purchase_order landed_cost_bill_ref_po
                      ON landed_cost_bill_ref_po.id = landed_cost_bill.ref_po_id
                """)
                landed_cost_order_number = SQL(
                    "COALESCE(landed_cost_bill_ref_po.name, landed_cost_bill_pos.names)"
                )
            order_number = SQL("""
                CASE WHEN landed_cost.vendor_bill_id IS NOT NULL THEN %s
                     ELSE %s
                END
            """, landed_cost_order_number, order_number)

        picking_number = SQL("CASE WHEN picking_type.code = 'incoming' THEN picking.name END")
        packing_cte = packing_join = SQL()
        if ('packing_lists_id' in self.env['account.move']._fields
                and 'packing_lists_id' in self.env['stock.picking']._fields):
            packing_cte = SQL("""
                , bill_packings AS (
                    SELECT DISTINCT bill.packing_lists_id, bill.company_id
                      FROM selected_bills
                      JOIN account_move bill ON bill.id = selected_bills.id
                     WHERE bill.packing_lists_id IS NOT NULL
                ), packing_grns AS (
                    SELECT receipt.packing_lists_id, receipt.company_id,
                           string_agg(DISTINCT receipt.name, ', ' ORDER BY receipt.name) AS names
                      FROM bill_packings
                      JOIN stock_picking receipt USING (packing_lists_id, company_id)
                      JOIN stock_picking_type receipt_type ON receipt_type.id = receipt.picking_type_id
                     WHERE receipt_type.code = 'incoming'
                  GROUP BY receipt.packing_lists_id, receipt.company_id
                )
            """)
            packing_join = SQL("""
                LEFT JOIN packing_grns ON move.move_type = 'in_invoice'
                     AND packing_grns.packing_lists_id = move.packing_lists_id
                     AND packing_grns.company_id = move.company_id
            """)
            picking_number = SQL("COALESCE(packing_grns.names, %s)", picking_number)
            if has_landed_cost_vendor_bill:
                landed_cost_packing_join = SQL("""
                    LEFT JOIN packing_grns landed_cost_packing_grns
                      ON landed_cost_packing_grns.packing_lists_id = landed_cost_bill.packing_lists_id
                     AND landed_cost_packing_grns.company_id = landed_cost_bill.company_id
                """)
                picking_number = SQL(
                    "COALESCE(landed_cost_packing_grns.names, %s)", picking_number
                )

        sale_line_field = self.env['account.move.line']._fields.get('sale_line_ids')
        picking_field = self.env['account.move']._fields.get('ref_picking_ids')
        has_sale_orders = (
            sale_line_field and sale_line_field.type == 'many2many'
            and sale_line_field.comodel_name == 'sale.order.line'
        )
        has_sale_deliveries = (
            picking_field and picking_field.type == 'many2many'
            and picking_field.comodel_name == 'stock.picking'
        )
        sales_cte = sales_order_cte = sales_delivery_cte = SQL()
        sales_order_join = sales_delivery_join = SQL()
        if has_sale_orders or has_sale_deliveries:
            sales_cte = SQL("""
                , selected_sales AS (
                    SELECT DISTINCT invoice.id, invoice.company_id
                      FROM account_move_line detail
                      JOIN account_move invoice ON invoice.id = detail.move_id
                     WHERE detail.id IN %(aml_ids)s
                       AND invoice.move_type IN ('out_invoice', 'out_refund')
                )
            """, aml_ids=tuple(aml_ids))
        if has_sale_orders:
            sales_order_cte = SQL("""
                , sales_orders AS (
                    SELECT invoice_line.move_id,
                           string_agg(DISTINCT sale_order.name, ', ' ORDER BY sale_order.name) AS names
                      FROM selected_sales
                      JOIN account_move_line invoice_line ON invoice_line.move_id = selected_sales.id
                      JOIN %(relation)s sale_link ON %(link_invoice_line)s = invoice_line.id
                      JOIN sale_order_line sale_line ON sale_line.id = %(link_sale_line)s
                      JOIN sale_order ON sale_order.id = sale_line.order_id
                  GROUP BY invoice_line.move_id
                )
            """, relation=SQL.identifier(sale_line_field.relation),
                link_invoice_line=SQL.identifier('sale_link', sale_line_field.column1),
                link_sale_line=SQL.identifier('sale_link', sale_line_field.column2))
            sales_order_join = SQL("""
                LEFT JOIN sales_orders ON sales_orders.move_id = move.id
            """)
            order_number = SQL("""
                CASE WHEN move.move_type IN ('out_invoice', 'out_refund') THEN sales_orders.names
                     ELSE %s
                END
            """, order_number)
        if has_sale_deliveries:
            sales_delivery_cte = SQL("""
                , sales_deliveries AS (
                    SELECT selected_sales.id AS move_id,
                           string_agg(DISTINCT delivery.name, ', ' ORDER BY delivery.name) AS names
                      FROM selected_sales
                      JOIN %(relation)s delivery_link
                        ON %(link_move_id)s = selected_sales.id
                      JOIN stock_picking delivery ON delivery.id = %(link_picking_id)s
                     WHERE delivery.company_id = selected_sales.company_id
                  GROUP BY selected_sales.id
                )
            """, relation=SQL.identifier(picking_field.relation),
                link_move_id=SQL.identifier('delivery_link', picking_field.column1),
                link_picking_id=SQL.identifier('delivery_link', picking_field.column2))
            sales_delivery_join = SQL("""
                LEFT JOIN sales_deliveries ON sales_deliveries.move_id = move.id
            """)
            picking_number = SQL("""
                CASE WHEN move.move_type IN ('out_invoice', 'out_refund') THEN sales_deliveries.names
                     ELSE %s
                END
            """, picking_number)

        # Stock valuation journal entries produced by a delivery are not Sales
        # Invoices. Get their SO and DO directly from the linked stock move.
        stock_sale_line_field = self.env['stock.move']._fields.get('sale_line_id')
        stock_sale_order_join = SQL()
        if (stock_sale_line_field and stock_sale_line_field.type == 'many2one'
                and stock_sale_line_field.comodel_name == 'sale.order.line'):
            stock_sale_order_join = SQL("""
                LEFT JOIN sale_order_line stock_sale_line ON stock_sale_line.id = stock.sale_line_id
                LEFT JOIN sale_order stock_sale_order ON stock_sale_order.id = stock_sale_line.order_id
            """)
            order_number = SQL("""
                CASE WHEN move.move_type = 'entry'
                               AND picking_type.code = 'outgoing'
                               AND stock_sale_order.id IS NOT NULL
                     THEN stock_sale_order.name
                     ELSE %s
                END
            """, order_number)
            picking_number = SQL("""
                CASE WHEN move.move_type = 'entry' AND picking_type.code = 'outgoing'
                     THEN picking.name
                     ELSE %s
                END
            """, picking_number)

        rows = self.env.execute_query(SQL("""
            WITH selected_bills AS (
                SELECT DISTINCT bill.id
                  FROM account_move_line detail
                  JOIN account_move bill ON bill.id = detail.move_id
                 WHERE detail.id IN %(aml_ids)s AND bill.move_type = 'in_invoice'
                       %(landed_cost_selected_bills)s
            ), bill_pos AS (
                SELECT bill_line.move_id,
                       string_agg(DISTINCT bill_po.name, ', ' ORDER BY bill_po.name) AS names
                  FROM selected_bills
                  JOIN account_move_line bill_line ON bill_line.move_id = selected_bills.id
                  JOIN purchase_order_line bill_pol ON bill_pol.id = bill_line.purchase_line_id
                  JOIN purchase_order bill_po ON bill_po.id = bill_pol.order_id
              GROUP BY bill_line.move_id
            )
            %(packing_cte)s
            %(sales_cte)s
            %(sales_order_cte)s
            %(sales_delivery_cte)s
            SELECT aml.id,
                   move.name,
                   product.default_code,
                   COALESCE(product_template.name ->> %(lang)s, product_template.name ->> 'en_US'),
                   %(order_number)s,
                   %(picking_number)s
              FROM account_move_line aml
              JOIN account_move move ON move.id = aml.move_id
         LEFT JOIN product_product product ON product.id = aml.product_id
         LEFT JOIN product_template product_template ON product_template.id = product.product_tmpl_id
         LEFT JOIN bill_pos ON bill_pos.move_id = move.id
                   %(landed_cost_join)s
                   %(landed_cost_bill_pos_join)s
         LEFT JOIN stock_move stock ON stock.id = move.stock_move_id
         LEFT JOIN stock_picking picking ON picking.id = stock.picking_id
         LEFT JOIN stock_picking_type picking_type ON picking_type.id = picking.picking_type_id
         LEFT JOIN purchase_order_line purchase_line
                   ON purchase_line.id = COALESCE(aml.purchase_line_id, stock.purchase_line_id)
         LEFT JOIN purchase_order po ON po.id = purchase_line.order_id
                   %(bill_ref_po_join)s
                   %(landed_cost_ref_po_join)s
                   %(packing_join)s
                   %(landed_cost_packing_join)s
                   %(sales_order_join)s
                   %(sales_delivery_join)s
                   %(stock_sale_order_join)s
             WHERE aml.id IN %(aml_ids)s
        """, bill_ref_po_join=bill_ref_po_join,
            landed_cost_selected_bills=landed_cost_selected_bills,
            landed_cost_join=landed_cost_join,
            landed_cost_bill_pos_join=landed_cost_bill_pos_join,
            landed_cost_ref_po_join=landed_cost_ref_po_join,
            landed_cost_packing_join=landed_cost_packing_join,
            packing_cte=packing_cte,
            packing_join=packing_join, sales_cte=sales_cte,
            sales_order_cte=sales_order_cte, sales_delivery_cte=sales_delivery_cte,
            sales_order_join=sales_order_join, sales_delivery_join=sales_delivery_join,
            stock_sale_order_join=stock_sale_order_join,
            order_number=order_number, picking_number=picking_number,
            aml_ids=tuple(aml_ids), lang=self.env.lang))
        metadata = {aml_id: dict(zip(GL_DETAIL_COLUMNS, columns)) for aml_id, *columns in rows}
        for lines in values.values():
            for (aml_id, _date), groups in lines.items():
                for line in groups.values():
                    if line and aml_id in metadata:
                        line.update(metadata[aml_id])
        return values, has_more
