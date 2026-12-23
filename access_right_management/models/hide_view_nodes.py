from odoo import fields, models, api, _
from lxml import etree


class HideViewNodes(models.Model):
    _name = 'hide.view.nodes'
    _description = 'Hide View Nodes'

    access_rights_management_id = fields.Many2one('access.rights.management', 'Access Management')
    model_id = fields.Many2one('ir.model', string='Model', index=True, required=True, ondelete='cascade')
    model_name = fields.Char(string='Model Name', related='model_id.model', readonly=True, store=True)

    btn_store_model_nodes_ids = fields.Many2many('store.model.nodes', 'btn_hide_view_nodes_store_model_nodes_rel',
                                                 'hide_id', 'store_id', string='Hide Button',
                                                 domain="[('node_option','=','button')]")
    page_store_model_nodes_ids = fields.Many2many('store.model.nodes', 'page_hide_view_nodes_store_model_nodes_rel',
                                                  'hide_id', 'store_id', string='Hide Tab/Page',
                                                  domain="[('node_option','=','page')]")

    def _store_btn_data(self, btn, smart_button=False, smart_button_string=False):
        # Check for 'string_value' in context
        string_value = self._context.get('string_value', False)

        store_model_button_obj = self.env['store.model.nodes']

        # Determine the button name
        name = smart_button_string if smart_button else btn.get('string') or string_value

        # Create the store record for the button
        store_model_button_obj.create({
            'model_id': self.model_id.id,
            'node_option': 'button',
            'attribute_name': btn.get('name'),
            'attribute_string': name,
            'button_type': btn.get('type'),
            'is_smart_button': smart_button,
        })

    def _get_smart_btn_string(self, btn_list, btn_type=False):
        store_model_button_obj = self.env['store.model.nodes']

        def _get_span_text(span_list):
            # Concatenate text from span elements
            return ' '.join(sp.text for sp in span_list if sp.text).strip()

        for btn in btn_list:
            name = ''

            # Attempt to extract the button's name from field or span elements
            field_list = btn.findall('field')
            if field_list:
                name = field_list[0].get('string')
            else:
                span_list = btn.findall('span') or btn.findall('div/span')
                if span_list:
                    name = _get_span_text(span_list)

            # Fallback to 'string' attribute if no name found
            if not name:
                name = btn.get('string', '')

            # Check conditions and handle smart button logic
            if name and btn_type in ['object', 'action']:
                domain = [
                    ('button_type', '=', btn.get('type')),
                    ('attribute_string', '=', name),
                    ('model_id', '=', self.model_id.id),
                    ('node_option', '=', 'button')
                ]
                if btn_type == 'object' or btn_type == 'action':
                    domain.append(('attribute_name', '=', btn.get('name')))

                smart_button_id = store_model_button_obj.search(domain)
                if smart_button_id:
                    smart_button_id[0].is_smart_button = True
                else:
                    self._store_btn_data(btn, smart_button=True, smart_button_string=name)

    @api.onchange('model_id')
    def _get_button(self):
        if not (self.model_id and self.model_name):
            return

        store_model_nodes_obj = self.env['store.model.nodes']
        view_obj = self.env['ir.ui.view']
        view_list = ['form', 'tree', 'kanban']

        def _store_button_data_if_needed(btn, btn_type):
            string_value = btn.get('string')
            if not string_value:
                return
            if btn.get('name'):
                domain = [
                    ('button_type', '=', btn_type),
                    ('attribute_string', '=', string_value),
                    ('attribute_name', '=', btn.get('name')),
                    ('model_id', '=', self.model_id.id),
                    ('node_option', '=', 'button')
                ]
                if not store_model_nodes_obj.search(domain):
                    self.with_context(string_value=string_value)._store_btn_data(btn)

        for view in view_list:
            for views in view_obj.search(
                    [('model', '=', self.model_name), ('type', '=', view)]):
                doc = etree.XML(views['arch'])
                # Process object buttons
                for btn in doc.xpath("//button[@type='object']"):
                    _store_button_data_if_needed(btn, 'object')

                # Process action buttons
                for btn in doc.xpath("//button[@type='action']"):
                    # Handle kanban view special case
                    if view == 'kanban' and not btn.get('string'):
                        try:
                            string_value = btn.text.strip() if btn.text and not btn.text.startswith('\n') else ''
                        except:
                            string_value = ''
                    else:
                        string_value = btn.get('string', '')
                    _store_button_data_if_needed(btn, 'action')

                # Tab Extraction (pages)
                for page in doc.xpath("//page"):
                    if page.get('string'):
                        domain = [
                            ('attribute_string', '=', page.get('string')),
                            ('model_id', '=', self.model_id.id),
                            ('node_option', '=', 'page')
                        ]
                        if page.get('name'):
                            domain += [('attribute_name', '=', page.get('name'))]
                        if not store_model_nodes_obj.search(domain, limit=1):
                            store_model_nodes_obj.create({
                                'model_id': self.model_id.id,
                                'attribute_name': page.get('name'),
                                'attribute_string': page.get('string'),
                                'node_option': 'page',
                            })
