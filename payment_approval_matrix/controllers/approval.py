# -*- coding: utf-8 -*-

from odoo import http, _
from odoo.http import request
from odoo.addons.web.controllers.main import DataSet
from odoo.exceptions import UserError

class ApprovalMatrix(DataSet):


    @http.route('/web/dataset/call_button', type='json', auth="user")
    def call_button(self, model, method, args, kwargs):
        return super().call_button(model, method, args, kwargs)




		# restrict_button_record_ids = request.env['user.restrict.button'].sudo().search([('ir_model_id.model','=',model),('button_name','=',method)])
		# if restrict_button_record_ids:
		# 	user_restrict_button = restrict_button_record_ids.filtered(lambda x:request.env.user.id in x.user_ids.ids)
		# 	if user_restrict_button:
		# 		raise UserError(_(user_restrict_button[0].show_msg))
        # val = {
        #         'amount': 1000,
        #         'currency_id': request.env['res.currency'].browse(119),
        #         'date': '2025-05-01',
        #         'model': 'account.move',
        #         'method': 'action_post',
        #         'res_id': rec.id,
        # }
        # res = self.env['payment.approval.matrix'].check(val)
        # if res:
        #     return res

