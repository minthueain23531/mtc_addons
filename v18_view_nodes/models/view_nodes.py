from odoo import fields, models, api, _
from lxml import etree


class StoreViewNodes(models.Model):
    _name = 'store.view.nodes'
    _description = 'Store View Nodes'
    _rec_name = 'attribute_string'

    model_id = fields.Many2one('ir.model', string='Model', index=True, ondelete='cascade', required=True)
    model_name = fields.Char(string='Model Name', related='model_id.model', readonly=True, store=True)
    node_option = fields.Selection([('button', 'Button'), ('page', 'Page'), ('link', 'Link')], string="Node Option",
                                   required=True)
    attribute_name = fields.Char('Attribute Name')
    attribute_string = fields.Char('Attribute String', required=True)

    button_type = fields.Selection([('object', 'Object'), ('action', 'Action')], string="Button Type")
    is_smart_button = fields.Boolean('Smart Button')

    def name_get(self):
        result = []
        for rec in self:
            name = rec.attribute_string
            if rec.attribute_name:
                name = name + ' (' + rec.attribute_name + ')'
                if rec.is_smart_button and rec.node_option == 'button':
                    name = name + ' (Smart Button)'
            result.append((rec.id, name))
        return result

    def _store_btn_data(self, btn, smart_button=False, smart_button_string=False):
        print ("STORE BTN DATA==>", self._context)
        model_id, model_name = self.get_model_info(self._context.get('model_name'))
        # Check for 'string_value' in context
        string_value = self._context.get('string_value', False)

        store_model_button_obj = self.env['store.view.nodes']

        # Determine the button name
        name = smart_button_string if smart_button else btn.get('string') or string_value

        # Create the store record for the button
        store_model_button_obj.create({
            'model_id': model_id.id,
            'node_option': 'button',
            'attribute_name': btn.get('name'),
            'attribute_string': name,
            'button_type': btn.get('type'),
            'is_smart_button': smart_button,
        })

    def get_model_info(self, name):
        model_id = self.env['ir.model'].sudo().search([('model', '=', name)])
        return model_id, model_id.model

    def check(self):
        model_id, model_name = self.get_model_info(self._context.get('model_name'))
        if not (model_id and model_name):
            return

        store_model_nodes_obj = self.env['store.view.nodes']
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
                    ('model_id', '=', model_id.id),
                    ('node_option', '=', 'button')
                ]
                if not store_model_nodes_obj.search(domain):
                    self.with_context(string_value=string_value)._store_btn_data(btn)

        for view in view_list:
            for views in view_obj.search(
                    [('model', '=', model_name), ('type', '=', view), ('inherit_id', '=', False)]):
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
                            ('model_id', '=', model_id.id),
                            ('node_option', '=', 'page')
                        ]
                        if page.get('name'):
                            domain += [('attribute_name', '=', page.get('name'))]
                        if not store_model_nodes_obj.search(domain, limit=1):
                            store_model_nodes_obj.create({
                                'model_id': model_id.id,
                                'attribute_name': page.get('name'),
                                'attribute_string': page.get('string'),
                                'node_option': 'page',
                            })
