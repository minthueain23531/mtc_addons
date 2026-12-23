from odoo import models,fields,api


class AccountMove(models.Model):
    _inherit = 'account.move'

    def get_custom_jr_domain(self):
        domain = super().get_custom_jr_domain()
        if self.order_type_id and self.move_type not in ['out_invoice', 'out_refund', 'out_receipt']:
            domain += [('order_type_ids', '=', self.order_type_id.id)]
        return domain

    # @api.model_create_multi
    # def create(self, vals_list):
    #     res = super(AccountMove, self).create(vals_list)
    #     for move in res:
    #         # purchase invoice
    #         if move.journal_id.type == 'purchase' and move.move_type == 'in_invoice' and move.order_type_id:
    #             journal = self.env['account.journal'].search(
    #                 [('type', '=', 'purchase'),('order_type_ids','=',move.order_type_id.id), ('is_return_journal', '=', False)])
    #             if not journal:
    #                 continue
    #             move.journal_id = journal
    #         # purchase return invoice
    #         elif move.journal_id.type == 'purchase' and move.move_type == 'in_refund' and move.order_type_id:
    #             journal = self.env['account.journal'].search(
    #                 [('type', '=', 'purchase'), ('order_type_ids', '=', move.order_type_id.id), ('is_return_journal', '=', True)])
    #             if not journal:
    #                 continue
    #             move.journal_id = journal
    #         # sale return invoice
    #         elif move.journal_id.type == 'sale' and move.move_type == 'out_refund' and move.order_type_id:
    #             journal = self.env['account.journal'].search(
    #                 [('type', '=', 'sale'), ('order_type_ids', '=', move.order_type_id.id), ('is_return_journal', '=', True)])
    #             if not journal:
    #                 continue
    #             move.journal_id = journal
    #         else:
    #             return res
    #     return res
