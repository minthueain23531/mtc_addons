from odoo import api, fields, models, _


class PurchaseRequest(models.Model):
    _inherit = 'purchase.request'

    purchase_requisition_ids = fields.One2many('purchase.requisition', 'purchase_request_id')
    purchase_agreement_no = fields.Char(
        string='Purchase Agreement No',
        compute='_compute_purchase_agreement_no',
    )

    @api.depends('purchase_requisition_ids.name', 'purchase_requisition_ids.picked')
    def _compute_purchase_agreement_no(self):
        requisitions = self.env['purchase.requisition'].search([
            ('purchase_request_ids', 'in', self.ids),
            ('picked', '=', True),
        ])
        agreements_by_request = {request_id: [] for request_id in self.ids}

        for requisition in requisitions:
            for request in requisition.purchase_request_ids:
                if request.id in agreements_by_request:
                    agreements_by_request[request.id].append(requisition.name)

        for rec in self:
            rec.purchase_agreement_no = ', '.join(agreements_by_request.get(rec.id, []))


class PurchaseRequestLine(models.Model):
    _inherit = 'purchase.request.line'

    purchase_requisition_line_ids = fields.Many2many(
        'purchase.requisition.line',
    )
    requisition_id = fields.Many2one('purchase.supplier.comparison')
