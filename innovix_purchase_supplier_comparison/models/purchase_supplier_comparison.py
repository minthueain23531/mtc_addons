from odoo import api, fields, models, _
from odoo.exceptions import ValidationError, UserError
from lxml import etree
from odoo.addons.dynamic_sequence_by_model.dynamic_sequence_by_model import get_dynamic_sequence
from datetime import date, datetime, timedelta
from odoo.tools import html2plaintext


# def group_by_vals(vals):
#     from collections import defaultdict
#
#     grouped = defaultdict(lambda: {"pa_line_ids": [], "product_qty": 0.0, "price_unit": 0.0, "product_uom_id": None,
#                                    "theoretical_quantity": 0.0})
#
#     for item in vals:
#         key = (item['product_id'],item['product_uom_id'], item['pr_id'])
#         grouped[key]["pa_line_ids"].extend(item['pa_line_ids'])
#         grouped[key]["product_qty"] = item['product_qty']
#         grouped[key]["price_unit"] = item['price_unit']
#         grouped[key]["product_uom_id"] = item['product_uom_id']
#         grouped[key]["theoretical_quantity"] = item['theoretical_quantity']
#
#     result = []
#     for (product_id, pr_id), data in grouped.items():
#         result.append({
#             "product_id": product_id,
#             "pr_id": pr_id,
#             "product_qty": data["product_qty"],
#             "price_unit": data["price_unit"],
#             "product_uom_id": data["product_uom_id"],
#             "theoretical_quantity": data["theoretical_quantity"],
#             "pa_line_ids": list(set(data["pa_line_ids"])),  # remove duplicates
#         })
#
#     return result
#

def group_by_vals(vals):
    from collections import defaultdict

    grouped = defaultdict(lambda: {
        "pa_line_ids": [],
        "product_qty": 0.0,
        "price_unit": 0.0,
        "product_uom_id": None,
        "theoretical_quantity": 0.0,
    })

    for item in vals:
        key = (item['product_id'], item['product_uom_id'], item['pr_id'])
        grouped[key]["pa_line_ids"].extend(item['pa_line_ids'])
        grouped[key]["product_qty"] = item['product_qty']
        grouped[key]["price_unit"] = item['price_unit']
        grouped[key]["product_uom_id"] = item['product_uom_id']
        grouped[key]["theoretical_quantity"] = item['theoretical_quantity']

    result = []
    for (product_id, product_uom_id, pr_id), data in grouped.items():
        result.append({
            "product_id": product_id,
            "product_uom_id": product_uom_id,
            "pr_id": pr_id,
            "product_qty": data["product_qty"],
            "price_unit": data["price_unit"],
            "theoretical_quantity": data["theoretical_quantity"],
            "pa_line_ids": list(set(data["pa_line_ids"])),
        })

    return result

class SelectionCriteria(models.Model):
    _name = 'selection.criteria'
    _description = "Selection Criteria"

    price = fields.Integer(string='Price')
    quantity = fields.Integer(string='Quality')
    service = fields.Integer(string='Service')
    on_time_delivery = fields.Integer(string='On Time Delivery')
    activities = fields.Integer(string='After sale/service activities')
    other = fields.Integer(string='Other')
    comparison_id = fields.Many2one('purchase.supplier.comparison', string="Comparison")
    total = fields.Float(string='Total', compute='_compute_total')
    pa_id = fields.Many2one('purchase.requisition', string="PA")
    partner_id = fields.Many2one('res.partner', string="Vendor", related='pa_id.vendor_id')

    def _compute_total(self):
        for rec in self:
            rec.total = rec.price + rec.quantity + rec.service + rec.on_time_delivery + rec.activities + rec.other

class ComparisonProduct(models.Model):
    _name = 'comparison.product'
    _description = "Comparison Product"

    product_id = fields.Many2one('product.product', string="Product")
    comparison_id = fields.Many2one('purchase.supplier.comparison', string="Comparison")
    product_qty = fields.Float(string="Quantity")
    product_uom_id = fields.Many2one('uom.uom', string="UoM")
    price_unit = fields.Float(string="Price")
    pr_no = fields.Char(string="PR No")
    row_no = fields.Integer(string="Row No")
    pr_id = fields.Many2one('purchase.request', string="PR ID")
    pa_ids = fields.Many2many('purchase.requisition', string="PA ids")
    pa_line_ids = fields.Many2many('purchase.requisition.line', string="PA Line")
    theoretical_quantity = fields.Float('On-Hand')


class PurchaseSupplierComparison(models.Model):
    _name = 'purchase.supplier.comparison'
    _inherit = ['mail.thread', 'mail.activity.mixin','innovix.dynamic.approval.mixin']
    # _inherits = {'purchase.request': 'request_id'}
    _description = 'PurchaseSupplierComparison'

    name = fields.Char(default=lambda self: _("New"), readonly=True)
    quotation_date = fields.Date(string="Quotation Date")
    date = fields.Date(default=lambda self: fields.Date.today())
    currency_id = fields.Many2one('res.currency', help='The currency used to enter statement', string="Currency")
    company_id = fields.Many2one('res.company', string='Company', required=True, readonly=True, index=True,
                                 default=lambda self: self.env.company)

    request_id = fields.Many2one('purchase.request')
    mi_ref = fields.Char(
        string="Inquiry No.",
        compute='_compute_mi_ref',
        store=False
    )
    order_type = fields.Many2one(
        'order.type',
        string="Order Type",
        compute='_compute_order_type',
        store=True
    )
    # request_ids = fields.One2many('purchase.request', 'purchase_supplier_comparison_id', required=True)
    # request_line_ids = fields.One2many('purchase.request.line', 'request_id', string="Request Lines",
    #                                    )
    # requisition_line_ids = fields.One2many('purchase.requisition.line', 'requisition_id', string="Request Lines")
    trade_term_id = fields.Many2one('trade.term', string='Trade Term')

    # Automatically fetch all requisitions linked to the selected request
    purchase_requisition_ids = fields.Many2many('purchase.requisition', 'comparison_pa_rel', 'comparison_id', 'pa_id',
                                                string="Purchase Agreements",
                                                domain="[('picked', '=', False),('state', 'not in', ('cancel','done'))]")
    active = fields.Boolean(default=True)
    state = fields.Selection([
        ('draft', 'Draft'),
        ('open', 'Opened'),
        ('picked', 'Picked'),
        ('approved', 'Approved'),
        ('reject', 'Rejected'),
        ('cancel', 'Cancelled')], default='draft', tracking=True)

    picked_purchase_requisition_id = fields.Many2one('purchase.requisition', string="Picked Purchase Agreement",
                                                     readonly=True)
    pa_status = fields.Selection(
        string="Purchase Agreement Status",
        related="picked_purchase_requisition_id.state",
        readonly=True,
        store=True,
    )

    prepared_employee_id = fields.Many2one('hr.employee', tracking=True, default=lambda self: self.env.user.employee_id,
                                           readonly=True)
    line_ids = fields.One2many('purchase.supplier.comparison.line', 'supplier_comparison_id')
    inquiry_no = fields.Char(string='Inquiry No')
    shipment_date = fields.Datetime(string='Shipment Date')
    shipment = fields.Char(string='Shipment Date')
    invoice_method = fields.Many2one('invoice.method', string='Invoice Method')
    price_validity = fields.Float(string='Price Validity')
    price_validity_text = fields.Char(string='Price Validity')
    reason = fields.Char('Pick Up Reason')
    supplier_mill_name = fields.Char(string="Mill")
    country_origin = fields.Many2one('res.country', string="Country Origin")

    # Fix Change
    remark = fields.Html(string="Internal Note", translate=False)
    vendor = fields.Char(string="Vendor", compute="_compute_vendor", store=True)
    purchase_request = fields.Char(
        string="Purchase Request",
        compute="_compute_purchase_request",
        store=True
    )
    comparison_product_line = fields.One2many('comparison.product', 'comparison_id', string="Comparison Product")
    payment_term_id = fields.Many2one('account.payment.term', string='Payment Terms')
    selection_line = fields.One2many('selection.criteria', 'comparison_id', string="Comparison Product")
    purchase_sequence_type_id = fields.Many2one('purchase.sequence.type', string="Purchase Sequence Type", related='picked_purchase_requisition_id.purchase_sequence_type_id', store=True)
    picked_pa_total = fields.Monetary(string='Picked Amount', compute='compute_get_pa_total')
    cost_saving = fields.Char('Cost Saving')
    saving = fields.Char('Savings %')
    backup_data_ref = fields.Char(string="Back Data Ref", tracking=True)


    # @api.depends('picked_purchase_requisition_id')
    def compute_get_pa_total(self):
        for rec in self:
            rec.picked_pa_total = rec.picked_purchase_requisition_id.amount_total * rec.picked_purchase_requisition_id.exchange_rate

    @api.constrains('purchase_requisition_ids')
    def set_initial_selection_data(self):
        self.selection_line = None
        if self.purchase_requisition_ids:
            line_vals = []
            for pa in self.purchase_requisition_ids:
                line_vals.append((0, 0, {
                    'pa_id': pa.id,
                }))
            self.selection_line = line_vals

    @api.constrains('purchase_requisition_ids', 'selection_line')
    def check_selection_criteria(self):
        if self.purchase_requisition_ids and self.selection_line:
            if len(self.selection_line) > len(self.purchase_requisition_ids):
                raise ValidationError('Invalid Action Selection Criteria.')

    # request_type_ids = fields.Many2many(
    #     'mr.request.type',
    #     string="Request Type",
    #     compute="_compute_request_type_id",
    #     store=False,
    # )
    #
    # @api.depends('purchase_requisition_ids.purchase_request_ids.request_type_ids')
    # def _compute_request_type_id(self):
    #     for rec in self:
    #         rec.request_type_ids = rec.mapped('purchase_requisition_ids.purchase_request_ids.request_type_ids')

    @api.depends('picked_purchase_requisition_id.vendor_id')
    def _compute_vendor(self):
        for rec in self:
            if rec.picked_purchase_requisition_id:
                rec.vendor = rec.picked_purchase_requisition_id.vendor_id.name or ""
            else:
                rec.vendor = ""

    @api.depends('purchase_requisition_ids.purchase_request_ids')
    def _compute_purchase_request(self):
        for rec in self:
            related_requests = rec.purchase_requisition_ids.mapped('purchase_request_ids.name')
            rec.purchase_request = ", ".join(related_requests) if related_requests else ""

    @api.depends('purchase_requisition_ids.purchase_request_ids.mi_ref')
    def _compute_mi_ref(self):
        for rec in self:
            related_requests = rec.purchase_requisition_ids.mapped('purchase_request_ids')
            rec.mi_ref = related_requests and related_requests[0].mi_ref or False

    @api.depends('purchase_requisition_ids.purchase_request_ids.order_type')
    def _compute_order_type(self):
        for rec in self:
            related_requests = rec.purchase_requisition_ids.mapped('purchase_request_ids')
            rec.order_type = related_requests and related_requests[0].order_type or False

    # @api.depends('purchase_requisition_ids')
    # def _compute_requisition(self):
    #     for rec in self:
    #         related_requests = rec.purchase_requisition_ids.mapped('purchase_request_ids')
    #         rec.order_type = related_requests and related_requests[0].order_type or False
    #         rec.mi_ref = related_requests and related_requests[0].mi_ref or False
            # rec.payment_term_id = related_requests and related_requests[0].payment_term_id.id or False

    def _prepare_result_lines(self):
        if self.picked_purchase_requisition_id:
            return self.picked_purchase_requisition_id.line_ids.mapped(lambda rec: (0, 0, {
                'product_id': rec.product_id.id,
                "qty": rec.product_qty,
                'unit_price': rec.price_unit,
            }))

    # @api.depends('purchase_requisition_ids.purchase_inquiry_ids')
    # def compute_inquiry_no(self):
    #     for record in self:
    #         inquiry_names = {
    #             inquiry.name
    #             for requisition in record.purchase_requisition_ids
    #             for inquiry in requisition.purchase_inquiry_ids
    #             if inquiry.name
    #         }
    #         record.inquiry_no = ', '.join(sorted(inquiry_names)) if inquiry_names else ''

    def set_comparison_id(self):
        for comparison in self:
            for requisition in comparison.purchase_requisition_ids:
                requisition.supplier_comparison_id = comparison.id

    def write(self, vals):
        res = super(PurchaseSupplierComparison, self).write(vals)
        self.set_comparison_id()
        if 'state' in vals and vals['state'] == 'approved':
            self._confirm_picked_requisition()
        return res

    # def _confirm_picked_requisition(self):
    #     for rec in self:
    #         if rec.picked_purchase_requisition_id and rec.picked_purchase_requisition_id.state != 'picked':
    #             rec.picked_purchase_requisition_id.write({'state': 'confirmed'})

    def _confirm_picked_requisition(self):
        for rec in self:
            if rec.picked_purchase_requisition_id and rec.picked_purchase_requisition_id.state == 'picked':
                rec.picked_purchase_requisition_id.write({'state': 'confirmed'})

    # @api.depends('request_id', 'purchase_requisition_ids')
    # def _compute_request_line(self):
    #     for rec in self:
    #         if rec.request_id:
    #             rec.request_line_ids = rec.request_id.request_line_ids
    #             for l in rec.request_line_ids:
    #                 l.purchase_requisition_line_ids = rec.purchase_requisition_ids.mapped('line_ids').filtered(
    #                     lambda x: x.product_id == l.product_id)
    #         else:
    #             rec.request_line_ids = False

    # @api.constrains('purchase_requisition_ids')
    # def _check_vendor_partner_type(self):
    #     for rec in self:
    #         if rec.purchase_requisition_ids:
    #             # collect all partner_type_id of vendors
    #             partner_types = rec.purchase_requisition_ids.mapped('vendor_id.partner_type_id')
    #             if len(set(partner_types.ids)) > 1:
    #                 raise UserError(_(
    #                     "You cannot select Purchase Agreements with different Partner Types. "
    #                     "All selected vendors must belong to the same Partner Type."
    #                 ))

    # @api.constrains('purchase_requisition_ids')
    def set_comparison_products(self):
        for rec in self:
            # clear existing lines
            rec.comparison_product_line = [(5, 0, 0)]

            vals = []
            lines = self.env['purchase.request.line']
            pr_ids = self.env['purchase.request']
            for pa in rec.purchase_requisition_ids:
                for pr in pa.purchase_request_ids:
                    for pr_line in pr.request_line_ids:
                        vals.update({
                            'product_id': pr_line.product_id,
                            'pr_id': pr.id,
                            'pa_ids': [pa.id],
                        })

            #     pr_ids |= req.purchase_request_ids
            # if pr_ids:
            #     # for req in rec.purchase_requisition_ids:
            #     #     lines |= req.line_ids  # union instead of += (more efficient)
            #     for req in pr_ids:
            #         lines |= req.request_line_ids

    #
    #
    #         # get unique product ids
    #         product_ids = set(lines.mapped('product_id.id'))
    #         row_no = 1
    #         for product_id in product_ids:
    #             match_lines = lines.filtered(lambda x: x.product_id.id == product_id)
    #             match_requests = self.env['purchase.request']
    #             if match_lines:
    #                 for match in match_lines:
    #                     match_requests |= match.requisition_id.purchase_request_ids
    #                 pr_no = " / ".join(str(rec.name) for rec in match_requests)
    #                 vals.append({
    #                     'row_no': row_no,
    #                     'product_id': product_id,
    #                     'product_qty': sum(match_lines.mapped('product_qty')),
    #                     'product_uom_id': match_lines[0].product_uom_id.id,
    #                     'price_unit': match_lines[0].product_id.list_price,
    #                     'pr_no': pr_no,
    #                 })
    #                 row_no += 1
    #
    #         if vals:
    #             rec.comparison_product_line = [(0, 0, v) for v in vals]

    @api.model_create_multi
    def create(self, vals_list):
        records = super(PurchaseSupplierComparison, self).create(vals_list)
        records._confirm_picked_requisition()
        for rec in records:
            rec.set_comparison_id()
        return records

    def write(self, vals):
        if 'picked_purchase_requisition_id' in vals:
            purchase_agreement = self.env['purchase.requisition'].browse(vals.get('picked_purchase_requisition_id'))
            short_code = purchase_agreement.purchase_sequence_type_id.short_code
            vals['name'] = get_dynamic_sequence(self, 'PC', short_code) or _('New')
        return super(PurchaseSupplierComparison, self).write(vals)

    def action_rest_to_draft(self):
        for rec in self:
            rec.state = 'draft'
            rec.current_state_id = False
        return True

    def action_confirm(self):
        self.state = 'open'
        self.prepared_employee_id = self.env.user.employee_id.id

    def _prepare_result_lines(self):
        if self.picked_purchase_requisition_id:
            return self.picked_purchase_requisition_id.line_ids.mapped(lambda rec: (0, 0, {
                'product_id': rec.product_id.id,
                "qty": rec.product_qty,
                'unit_price': rec.price_unit,
            }))

    def action_open_comparison_view(self):
        ...
        return {
            "name": f"{self.display_name} Comparison",
            "type": "ir.actions.client",
            "tag": "innovix_purchase_supplier_comparison.ComparisonView",
            "target": "current",
        }

    def get_comparison_data(self):
        self.update_comparison_datas()
        specification = {
            "id": {},
            # "request_id": {
            #     "fields": {
            #         "name": {},
            #         "date": {},
            #     }
            # },
            "date": {},
            "name": {},
            "cost_saving": {},
            "saving": {},
            "purchase_requisition_ids": {
                "fields": {
                    "id": {},
                    "description": {},
                    "purchase_request_ids":
                        {
                            "fields":
                                {
                                    'display_name': {},
                                    'date': {},
                                    'schedule_date': {},
                                }
                        }
                    ,
                    "display_name": {},
                    "mill": {},
                    "date_start": {},
                    "date_end": {},
                    "total_landed_cost": {},
                    "cost_saving": {},
                    "saving": {},
                    "picking_type_id": {
                        "fields": {
                            'display_name': {},
                            'warehouse_id': {
                                "fields": {
                                    "name": {},
                                }
                            },
                        }
                    },
                    "name": {},
                    "country_id": {
                        "fields": {
                            "name": {},
                        }
                    },
                    "trade_term_id": {
                        "fields": {
                            "name": {},
                        }
                    },
                    "payment_term_id": {
                        "fields": {
                            "name": {},
                        }
                    },
                    "price_validity": {},
                    "price_validity_text": {},
                    "reason": {},
                    "quotation_date": {},
                    "tax_type": {},
                    "invoice_method": {
                        "fields": {
                            "name": {},
                        }
                    },
                    "shipment": {},
                    "vendor_id": {
                        "fields": {
                            "display_name": {},
                            "supplier_mill_name": {},
                            "country_id": {
                                "fields": {
                                    "name": {},
                                }
                            },
                            "property_payment_term_id": {
                                "fields": {
                                    "name": {},
                                }
                            }
                        }
                    },
                    "currency_id": {
                        "fields": {
                            "display_name": {},
                        },
                    },
                    "payment_term_id": {
                        "fields": {
                            "display_name": {},
                        },
                    },
                    # "line_ids": {
                    #     "fields": {
                    #         "id": {},
                    #         "price_unit": {},
                    #         "product_id": {
                    #             "fields": {"display_name": {}},
                    #         },
                    #     },
                    # },
                    "line_ids": {
                        "fields": {
                            "id": {},
                            "product_id": {
                                "fields": {
                                    "display_name": {},
                                }
                            },
                            "product_qty": {},
                            "product_uom_id": {"fields": {"display_name": {}}},
                            "price_unit": {},
                        }
                    },
                }
            },
            "picked_purchase_requisition_id": {
                "fields": {
                    "vendor_id": {"fields": {"display_name": {}}},
                    "display_name": {},
                    "reason": {},
                    "country_id": {"fields": {"display_name": {}}},
                    "trade_term_id": {
                        "fields": {
                            "name": {},
                        }
                    },
                    "documents_need": {},
                    "purpose": {},
                }
            },
            "selection_line": {
                "fields": {
                    "id": {},
                    "price": {},
                    "quantity": {},
                    "service": {},
                    "on_time_delivery": {},
                    "activities": {},
                    "other": {},
                    "total": {},
                    "pa_id": {
                        "fields": {
                            "id": {},
                            "name": {},
                        }
                    },
                }
            },
            "comparison_product_line": {
                "fields": {
                    "id": {},
                    "product_id": {
                        "fields": {
                            "display_name": {},
                        }
                    },
                    "product_qty": {},
                    "product_uom_id": {"fields": {"display_name": {}}},
                    "price_unit": {},
                    "pr_no": {},
                    "pr_id": {
                        "fields": {
                            "display_name": {},
                            'date': {},
                            'schedule_date': {},
                        }
                    },
                    "row_no": {},
                    "pa_line_ids":
                        {
                            "fields":
                                {
                                    'id': {},
                                    'requisition_id': {},
                                    'price_unit': {},
                                    'subtotal_with_tax': {},
                                }
                        },
                    "theoretical_quantity": {},
                }
            },
            "prepared_employee_id": {"fields": {"display_name": {}}},

            "approve_1_id": {"fields": {"display_name": {}}},
            "approve_1_remark": {},

            "approve_2_id": {"fields": {"display_name": {}}},
            "approve_2_remark": {},

            "approve_3_id": {"fields": {"display_name": {}}},
            "approve_3_remark": {},

            "approve_4_id": {"fields": {"display_name": {}}},
            "approve_4_remark": {},

            "approve_5_id": {"fields": {"display_name": {}}},
            "approve_5_remark": {},

            "approve_6_id": {"fields": {"display_name": {}}},
            "approve_6_remark": {},

            "approve_7_id": {"fields": {"display_name": {}}},
            "approve_7_remark": {},
        }
        result = self.web_read(specification)
        total_lines = {'lines': []}
        for rslt in result:
            for cmp in rslt.get('comparison_product_line', []):
                for pa_line in cmp.get('pa_line_ids', []):
                    line = self.env['purchase.requisition.line'].browse(pa_line.get('id'))
                    pa_line['subtotal_with_tax'] = line.subtotal_with_tax or 0.0
            if rslt.get('purchase_requisition_ids'):
                rslt['pa_array'] = list(range(1, len(rslt['purchase_requisition_ids']) * 2 + 1))
                for pr in rslt.get('purchase_requisition_ids'):
                    pr['description'] = html2plaintext(pr.get('description') or '')
                    pr_id = self.env['purchase.requisition'].browse(int(pr['id']))
                    total_qty = sum(pr_id.line_ids.mapped('product_qty')) or 0.0
                    total_amount = sum(pr_id.line_ids.mapped('subtotal_with_tax')) or 0.0
                    price_unit = (total_amount / total_qty) if total_qty else 0.0

                    total_lines['lines'].append({
                        'id': pr_id.id,
                        'price_unit': price_unit,
                        'amount': total_amount,
                    })
            add_list = []
            qty = stock = price_unit = 0.0
            if rslt.get('comparison_product_line'):
                for cmp in rslt.get('comparison_product_line'):
                    qty += cmp.get('product_qty')
                    # price_unit += cmp.get('price_unit')
                    stock += cmp.get('theoretical_quantity')
                    if cmp.get('pr_id'):
                        if cmp['pr_id']['id'] not in add_list:
                            cmp['pr_id']['date'] = (cmp['pr_id']['date'] + timedelta(hours=6, minutes=30)).date() if cmp['pr_id']['date'] else cmp['pr_id']['date']

                            cmp['pr_id']['schedule_date'] = (cmp['pr_id']['schedule_date'] + timedelta(hours=6, minutes=30)).date() if cmp['pr_id']['schedule_date'] else cmp['pr_id']['schedule_date']
                        add_list.append(cmp['pr_id']['id'])
                total_lines.update({
                    'product_qty': qty,
                    'price_unit': price_unit,
                    'theoretical_quantity': stock,
                })
            rslt['total_lines'] = total_lines
        return result

    def update_comparison_datas(self):
        for rec in self:
            if not self.selection_line:
                raise ValidationError('Please check selection Criteria')
            # clear existing lines
            rec.comparison_product_line = [(5, 0, 0)]

            vals = []
            for pa in rec.purchase_requisition_ids:
                for pr in pa.purchase_request_ids:
                    for pr_line in pr.request_line_ids:
                        # and x.product_uom_id == pr_line.unit
                        pa_line_id = pa.line_ids.filtered(
                            lambda x: x.product_id == pr_line.product_id and x.purchase_request_id == pr)
                        last_price = self.env['purchase.order.line'].search([('product_id', '=', pr_line.product_id.id)],
                                                                        order='id desc', limit=1)
                        if pa_line_id:
                            vals.append({
                                'product_id': pa_line_id[0].product_id.id,
                                'pr_id': pr.id,
                                'product_qty': pa_line_id[0].product_qty,
                                'price_unit': last_price.price_unit if last_price else 0.0,
                                'product_uom_id': pa_line_id[0].product_uom_id.id,
                                'theoretical_quantity': self.get_theoretical_quantity(pa_line_id[0].product_id.id,
                                                                                      pa.picking_type_id.warehouse_id.lot_stock_id.id),
                                'pa_line_ids': [pa_line_id[0].id],
                                # 'pa_line_ids': pa_line_id.ids,
                            })
            if vals:
                vals = group_by_vals(vals)
                for val in vals:
                    if val.get('pa_line_ids'):
                        val['pa_line_ids'] = [(6, 0, val.get('pa_line_ids', []))]
                rec.comparison_product_line = [(0, 0, v) for v in vals]

    def get_theoretical_quantity(self, product_id, location_id, lot_id=None, package_id=None, owner_id=None,
                                 to_uom=None):
        product_id = self.env['product.product'].browse(product_id)
        product_id.check_access_rights('read')
        product_id.check_access_rule('read')

        location_id = self.env['stock.location'].browse(location_id)
        lot_id = self.env['stock.lot'].browse(lot_id)
        to_uom = self.env['uom.uom'].browse(to_uom)
        quants = self.env['stock.quant']._gather(product_id, location_id, lot_id=lot_id)
        if lot_id:
            quants = quants.filtered(lambda q: q.lot_id == lot_id)
        theoretical_quantity = sum([quant.quantity for quant in quants])
        if to_uom and product_id.uom_id != to_uom:
            theoretical_quantity = product_id.uom_id._compute_quantity(theoretical_quantity, to_uom, rounding_method='HALF-UP')
        return theoretical_quantity

    def unlink(self):
        for record in self:
            if record.state != 'draft':
                raise ValidationError(_("Only records in 'Draft' state can be deleted."))
        return super(PurchaseSupplierComparison, self).unlink()

    # for report_py3o
    # @api.depends('purchase_requisition_ids')
    # def _get_pa(self):
    #     res = []
    #     for rec in self:
    #         pa_list = rec.purchase_requisition_ids.mapped('name')
    #         res.append(", ".join(pa_list) if pa_list else "")
    #         return res
    @api.depends('purchase_requisition_ids')
    def _get_pa(self):
        for rec in self:
            pa_list = rec.purchase_requisition_ids.mapped('name')
            return ", ".join(pa_list) if pa_list else ""

    def get_print_time(self):
        utc_now = datetime.utcnow()
        real_time = utc_now + timedelta(hours=6, minutes=30)
        return real_time.strftime("%H:%M:%S")

    def _get_print_time_str(self):
        return fields.Date.context_today(self).strftime("%Y%m%d")

    def print_comparison_report_template(self):
        state = self._context.get('state')
        return self.env.ref('innovix_purchase_supplier_comparison.report_comparison_print_pdf').report_action(
            self, data={'state': state or []})
