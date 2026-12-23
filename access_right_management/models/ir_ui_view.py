from odoo import models, _


class IrUiView(models.Model):
    _inherit = 'ir.ui.view'

    def _postprocess_tag_field(self, node, name_manager, node_info):
        self.env.registry.clear_all_caches()
        super(IrUiView, self)._postprocess_tag_field(node, name_manager, node_info)
        hide_field_ids = self.env.user.access_rights_management_ids.hide_field_ids.filtered(
            lambda x: x.model_name == name_manager.model._name)
        for hide_fild in hide_field_ids:
            if node.get('name') in hide_fild.field_ids.mapped('name'):
                if hide_fild.invisible:
                    node.set('invisible', '1')
                if hide_fild.readonly:
                    node.set('readonly', '1')
                    node.set('force_save', '1')
                if hide_fild.required:
                    node.set('required', '1')
                # if hide_fild.external_link:
                #     node.set('no_open', '1')
                # Handle external link (for Many2one fields)
                if hide_fild.external_link:
                    options = node.get('options') or "{}"
                    try:
                        opts = eval(options)
                    except Exception:
                        opts = {}
                    opts['no_open'] = True  # Disable external link
                    node.set('options', str(opts))

    def _postprocess_tag_button(self, node, name_manager, node_info):
        self.env.registry.clear_all_caches()
        btn_nodes = self.env.user.access_rights_management_ids.hide_view_nodes_ids.btn_store_model_nodes_ids.filtered(
            lambda x: x.model_name == name_manager.model._name)

        if not btn_nodes:
            return  # No need to process further if no buttons need hiding

        button_name = node.get('name')
        button_string = node.get('string')

        for btn in btn_nodes:
            if btn.attribute_name == button_name and (not button_string or( _(btn.attribute_string) == button_string)):
                node.set('invisible', '1')
                node.attrib.pop('attrs', None)  # Remove 'attrs' if it exists
                break  # Exit loop early once a match is found

    def _postprocess_tag_page(self, node, name_manager, node_info):
        self.env.registry.clear_all_caches()
        page_nodes = self.env.user.access_rights_management_ids.hide_view_nodes_ids.page_store_model_nodes_ids.filtered(
            lambda x: x.model_name == name_manager.model._name)
        if not page_nodes:
            return  # No need to process further if there are no hidden pages

        page_name = node.get('name')
        page_string = node.get('string')

        for tab in page_nodes:
            if page_string and _(tab.attribute_string) == page_string:
                if not page_name or tab.attribute_name == page_name:
                    node.set('invisible', '1')
                    node.attrib.pop('attrs', None)  # Remove 'attrs' if it exists
                    break  # Exit loop early after the first match
