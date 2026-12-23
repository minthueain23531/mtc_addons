from odoo import models, fields, api, _
import ast


class RequestType(models.Model):
    _name = "mr.request.type"
    _description = "Material Request Type"

    name = fields.Char('Name', required=True)
    line_ids = fields.One2many('mr.request.type.line', 'req_type_id', string="Request Line")
    is_usage = fields.Boolean('Is Usage')
    is_purchase_request = fields.Boolean('Is Purchase Request')
    is_warehouse_transfer = fields.Boolean('Is Warehouse Transfer')
    is_production_sub_con = fields.Boolean('Is Production Sub Con',default=False)
    is_service_sub_con = fields.Boolean('Is Service Sub Con', default=False)


    def check(self, btn):
        domain = '[]'
        if btn:
            line_ids = self.line_ids.filtered(lambda x: x.btn_store_view_node_id.attribute_name == btn)
            if line_ids:
                domain = line_ids[0].domain
        domain = ast.literal_eval(domain)
        return domain


class RequestTypeLine(models.Model):
    _name = "mr.request.type.line"
    _description = "Material Request Line"

    name = fields.Char('Name')
    req_type_id = fields.Many2one('mr.request.type', string="Type ID")
    # btn_store_view_nodes_ids = fields.Many2many('store.view.nodes', 'btn_mr_view_nodes_store_model_nodes_rel',
    #                                              'req_id', 'store_id', string='Buttons',
    #                                              domain="[('model_id.model','=','material.requisition'), ('node_option','=','button')]")
    btn_store_view_node_id = fields.Many2one('store.view.nodes', string="Button", domain="[('model_id.model','=','material.requisition'), ('node_option','=','button')]")
    domain = fields.Char(string="Domain", default='[]')

    @api.onchange('req_type_id')
    def onchange_req_type_id(self):
        self.env['store.view.nodes'].search([]).with_context(model_name='material.requisition').check()
