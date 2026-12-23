from odoo import models, _


class IrUiView(models.Model):
    _inherit = 'ir.ui.view'

    def _postprocess_tag_button(self, node, name_manager, node_info):
        button_name = node.get('name')
        button_string = node.get('string')
        print ("BUTTON INFO==>", button_name, "==>str=>", button_string)
        print ("_postprocess_tag_button......append......")
        super(IrUiView, self)._postprocess_tag_button(node, name_manager, node_info)

