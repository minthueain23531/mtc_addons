from odoo import models, fields

class IsoDocument(models.Model):
    _name = "iso.document"
    _description = "ISO Document"

    model_id = fields.Many2one(
        'ir.model',
        string="Related Model",
        ondelete='cascade'
    )
    report_id = fields.Many2one(
        'ir.actions.report',
        string="Related Report",
        required=True,
        ondelete='cascade'
    )
    iso_number = fields.Char("ISO Number", required=True)
    issue_date = fields.Date("Issue Date")
    effective_date = fields.Date("Effective Date")
