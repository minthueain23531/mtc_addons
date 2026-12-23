# Copyright 2019 Ecosoft Co., Ltd. (http://ecosoft.co.th)
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).

from odoo import api, fields, models, _
from odoo.exceptions import UserError
from odoo.exceptions import ValidationError


class MultiUomReport(models.TransientModel):
    _name = "multi.uom.view"
    _description = "Multi UOM View"
    _order = "date"

    date = fields.Datetime()
    product_id = fields.Many2one(comodel_name="product.product")
    product_qty = fields.Float()
    product_uom_qty = fields.Float()
    product_uom = fields.Many2one(comodel_name="uom.uom")
    reference = fields.Char()
    location_id = fields.Many2one(comodel_name="stock.location")
    location_dest_id = fields.Many2one(comodel_name="stock.location")
    is_initial = fields.Boolean()
    product_in = fields.Float()
    product_out = fields.Float()
    picking_id = fields.Many2one(comodel_name="stock.picking")
    ##############
    value = fields.Float()
    category_id = fields.Many2one(comodel_name="product.category")
    ################

    def name_get(self):
        result = []
        for rec in self:
            name = rec.reference
            if rec.picking_id.origin:
                name = "{} ({})".format(name, rec.picking_id.origin)
            result.append((rec.id, name))
        return result


class InventoryMultiUomReport(models.TransientModel):
    _name = "report.inventory.multi.uom.report"
    _description = "Inventory Multi UOM Report"

    # Filters fields, used for data computation
    date_from = fields.Date()
    date_to = fields.Date()
    product_ids = fields.Many2many(comodel_name="product.product")
    location_id = fields.Many2one(comodel_name="stock.location")
    #######################
    category_id = fields.Many2one(comodel_name="product.category")
    #########################
    # Data fields, used to browse report data
    # results = fields.Many2many(
    #     comodel_name="multi.uom.view",
    #     compute="_compute_results",
    #     help="Use compute fields, so there is nothing store in database",
    # )

    def get_data(self):
        # self.ensure_one()
        # date_from = self.date_from or "0001-01-01"
        # self.date_to = self.date_to or fields.Date.context_today(self)
        # locations = self.env["stock.location"].search(
        #     [("id", "child_of", [self.location_id.id])]
        # )
        condition_str = " "
        if self.date_from and self.date_to:
            condition_str += " and TO_CHAR(svl.create_date, 'YYYY-MM-DD') between '" + str(
                self.date_from) + "' and '" + \
                             str(self.date_to) + "'"

        if self.category_id:
            condition_str += " and pt.categ_id = " + str(self.category_id.id)

        if self.product_ids:
            pt_ids = tuple(self.product_ids.ids)
            if len(self.product_ids) == 1:
                condition_str += " and svl.product_id in ({})".format(pt_ids[0])
            else:
                condition_str += " and svl.product_id in {}".format(pt_ids)
        self._cr.execute(
            """
            select pt.name pt_name,sum(svl.quantity) qty,uom.name uom_name,uom_po.name po_uom,pp.default_code pt_code,round(sum ((uom_po.factor/uom.factor)*svl.quantity),2) qty_po,sum(svl.value) val
            from stock_valuation_layer svl
            inner join product_product pp on pp.id = svl.product_id
            inner join product_template pt on pt.id = pp.product_tmpl_id
            inner join uom_uom uom on uom.id = pt.uom_id
            inner join uom_uom uom_po on uom_po.id = pt.uom_po_id
            where pt.type='consu'
            """+condition_str+""" group by pt.name,pp.default_code,uom.name,uom_po.name """,
        )
        print ('condition_str...', condition_str)

        records = self.env.cr.dictfetchall()

        if not records:
            raise ValidationError("There is no data.")

        return records
        return records


    ########################
    def print_report(self, report_type="qweb"):
        self.ensure_one()
        action = (
            report_type == "xlsx"
            and self.env.ref("inventory_multi_uom_report.action_multi_uom_report_xlsx")
            or self.env.ref("inventory_multi_uom_report.action_multi_uom_report_pdf")
        )
        return action.report_action(self, config=False)

    # def _get_html(self):
    #     result = {}
    #     rcontext = {}
    #     report = self.browse(self._context.get("active_id"))
    #     if report:
    #         rcontext["o"] = report
    #         result["html"] = self.env.ref(
    #             "stock_card_report.report_stock_card_report_html"
    #         )._render(rcontext)
    #     return result
    #
    # @api.model
    # def get_html(self, given_context=None):
    #     return self.with_context(given_context)._get_html()
