from odoo import models, fields, api


class ShippingDocument(models.Model):
    _name = 'shipping.document'
    _inherit = ['mail.thread']
    _description = 'Shipping Document'

    name = fields.Char(string='Name', tracking=True, copy=False, readonly=True)
    company_id = fields.Many2one('res.company', string='Company', index=True, default=lambda self: self.env.company)
    department_id = fields.Many2one('hr.department', string="Department")
    document_line = fields.One2many('shipping.document.line', 'shipping_document_id', string='Document Lines', store=True)
    prepared_date =fields.Date(string='Prepared Date')
    approved_date =fields.Date(string='Approved Date')
    state = fields.Selection([('draft', 'Draft'),
                              ('submit', 'Submit'),
                              ('prepared_by', 'Prepared By'),
                              ('approved_by', 'Approved By'),
                              ('close', 'Closed'), ],
                             string='Status', default='draft', copy=False, index=True, readonly=True, store=True,
                             tracking=True)
    def action_submit(self):
        self.write({'state': 'submit'})

    def action_prepared_by(self):
        self.write({'state':'prepared_by'})

    def action_approved_by(self):
        self.write({'state':'approved_by'})

    def action_manual_close(self):
        self.write({'state': 'close'})

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if not vals.get('name'):
                vals['name'] = self.env['ir.sequence'].next_by_code(
                    'shipping.document'
                ) or _('New')
        return super().create(vals_list)

class ShippingDocumentLine(models.Model):
    _name = 'shipping.document.line'
    _description = 'Shipping Document Line'

    no = fields.Integer(string='No.', compute='_compute_no', store=True)
    document_id = fields.Many2one('documents.document',string='Document Name')
    file_location = fields.Char(
        string="File Location",
        compute="_compute_file_location",
        store=True
    )
    remark = fields.Char(string="Remark")
    shipping_document_id = fields.Many2one('shipping.document', string='Shipping Document', index=True, required=True, ondelete='cascade')


    @api.depends('shipping_document_id.document_line')
    def _compute_no(self):
        for line in self:
            lines = line.shipping_document_id.document_line
            line.no = list(lines).index(line) + 1 if line in lines else 0

    @api.depends('document_id.folder_id', 'document_id.attachment_id')
    def _compute_file_location(self):
        for rec in self:
            folder_name = rec.document_id.folder_id.name if rec.document_id.folder_id else ''
            file_name = rec.document_id.attachment_id.name if rec.document_id.attachment_id else ''
            rec.file_location = f"{folder_name}/{file_name}"