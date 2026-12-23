# -*- coding: utf-8 -*-

from odoo import fields, models, api

class SaleOrder(models.Model):
    """ Add domain value for inherited fields """
    _inherit = 'sale.order'

    partner_id = fields.Many2one(
        "res.partner",
        string="Customer",
        domain="[('state', 'in', ['approved']), ('customer_rank', '>', 0)]",
        help="We can see the approved partner here"
    )
    request_customer_count = fields.Integer(compute="_compute_request_customer_ids")
    approve_partner = fields.Boolean(compute="_compute_is_approve_partner", store=False)

    @api.depends('partner_id')
    def _compute_is_approve_partner(self):
        for rec in self:
            rec.approve_partner = True if rec.partner_id.state == 'approved' else False

    def _compute_request_customer_ids(self):
        for record in self:
            record.request_customer_count = self.env['customer.approval.request'].search_count(
                [('partner_id', '=', record.partner_id.id)])

    def action_request_customer_approval(self):
        """ Opens the Customer Approval Request form with pre-filled customer """
        return {
            'type': 'ir.actions.act_window',
            'name': 'Customer Approval Request',
            'res_model': 'customer.approval.request',
            'view_mode': 'form',
            'view_type': 'form',
            'target': 'current',
            'context': {
                'default_partner_id': self.partner_id.id,
            }
        }

    def action_open_request_customer(self):
        """ Opens the Customer Approval Request form from sale quotation with button box """
        return {
            "name": f"{self.display_name} Approval Request Customer",
            "type": "ir.actions.act_window",
            "res_model": "customer.approval.request",
            "view_mode": "form",
            'context': {
                'default_partner_id': self.partner_id.id,
            }
        }

