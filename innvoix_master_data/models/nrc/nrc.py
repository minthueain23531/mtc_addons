from odoo import models, fields, api

class NRCCode(models.Model):
    _name = "nrc.code"
    _order = "name asc"
    _description = 'NRC Code'

    name = fields.Char('Name (Myn)', required=True)
    name2 = fields.Char('Name (Eng)')
    nrc_no_id = fields.Many2one('nrc.no', string='NRC No.', required=True)

    @api.depends('name','name2')
    def name_get(self):
        result = []
        for rec in self:
            name = rec.name
            if rec.name2:
                name += ' ' + rec.name2
            result.append((rec.id, name))
        return result

class NRCNo(models.Model):
    _name = "nrc.no"
    _order = "name asc"
    _description = "NRC Number"

    name = fields.Char('Number', required=True)
    body = fields.Html('Contents')

class NRCType(models.Model):
    _name = "nrc.type"
    _order = "name asc"
    _description = "NRC Type"

    name = fields.Char('Type', required=True)