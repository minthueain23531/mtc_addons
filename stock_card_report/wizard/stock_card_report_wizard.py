# Copyright 2019 Ecosoft Co., Ltd. (http://ecosoft.co.th)
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).

from odoo import api, fields, models, _
from odoo.tools.safe_eval import safe_eval
from odoo.exceptions import ValidationError


class StockCardReportWizard(models.TransientModel):
    _name = "stock.card.report.wizard"
    _description = "Stock Card Report Wizard"

    date_range_id = fields.Many2one(comodel_name="date.range", string="Period")
    date_from = fields.Date(string="Start Date")
    date_to = fields.Date(string="End Date")

    #########################
    def _company_id_domain(self):
        return [('id', 'in', self.env.user.company_ids.ids)]

    company_id = fields.Many2one('res.company', 'Company', domain=_company_id_domain,
                                 default=lambda self: self.env.user.company_id.id)
    location_ids = fields.Many2many("stock.location", string="Locations",
                                    domain="[ '|', ('company_id', '=', False), ('company_id', '=', company_id),('usage', '=', 'internal')]")
    product_ids = fields.Many2many("product.product", string="Products",
                                   domain="['|', ('company_id', '=', False), ('company_id', '=', company_id)]")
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
    check_no_move = fields.Boolean(string="Include no move in period")

    # @api.onchange('category_id')
    # def _onchange_category_id(self):
    #     if self.category_id:
    #         product_ids = self.env['product.product'].search([('categ_id', 'child_of', self.category_id.id)])
    #         return {'domain': {'product_ids': [('id', 'in', product_ids.ids)]}, 'value': {'product_ids': False}}
    #     if not self.category_id:
    #         self.update({'product_ids': False})
    @api.constrains('date_from', 'date_to')
    def _check_date_range(self):
        for wizard in self:
            if wizard.date_from and wizard.date_to:
                if wizard.date_to < wizard.date_from:
                    raise ValidationError(
                        _("End Date cannot be earlier than Start Date.")
                    )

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

    # Add these fields
    group_category_domain = fields.Char(compute='_compute_group_category_domain', store=False)
    sub_category_domain = fields.Char(compute='_compute_sub_category_domain', store=False)

    ########################

    @api.onchange("date_range_id")
    def _onchange_date_range_id(self):
        self.date_from = self.date_range_id.date_start
        self.date_to = self.date_range_id.date_end

    def button_export_html(self):
        self.ensure_one()
        action = self.env.ref("stock_card_report.action_report_stock_card_report_html")
        vals = action.sudo().read()[0]
        context = vals.get("context", {})
        if context:
            if isinstance(context, str):
                context = safe_eval(context)
            else:
                context = dict(context)
        else:
            context = {}
        model = self.env["report.stock.card.report"]
        report = model.create(self._prepare_stock_card_report())
        context["active_id"] = report.id
        context["active_ids"] = report.ids
        context["active_model"] = model._name
        vals["context"] = context
        vals["type"] = "ir.actions.client"
        return vals

    def button_export_pdf(self):
        self.ensure_one()
        report_type = "qweb-pdf"
        return self._export(report_type)

    def button_export_xlsx(self):
        self.ensure_one()
        report_type = "xlsx"
        return self._export(report_type)

    def _prepare_stock_card_report(self):
        self.ensure_one()
        ###################
        if self.category_id:
            if not self.product_ids:
                product_ids = self.env['product.product'].search([('categ_id', 'child_of', self.category_id.id)])
            else:
                product_ids = self.product_ids
        elif self.product_ids:
            product_ids = self.product_ids
        else:
            product_ids = self.env["product.product"].search([])

        ###################
        return {
            "company_id": self.company_id.id,
            "date_from": self.date_from,
            "date_to": self.date_to or fields.Date.context_today(self),
            "product_ids": [(6, 0, product_ids.ids)],
            "location_ids": [(6, 0, self.location_ids.ids)],
            "category_id": self.category_id.id,
            "check_no_move": self.check_no_move,
            #########
        }

    def _export(self, report_type):
        model = self.env["report.stock.card.report"]
        report = model.create(self._prepare_stock_card_report())
        return report.print_report(report_type)
