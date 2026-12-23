from odoo import api, fields, models
from lxml import etree
import ast


class BaseModel(models.AbstractModel):
    _inherit = 'base'

    @api.model
    def get_views(self, views, options=None):
        result = super(BaseModel, self).get_views(views, options)

        server_actions = self.env.user.access_rights_management_ids.remove_action_ids.server_action_ids.mapped(
            'action_id.id')
        report_actions = self.env.user.access_rights_management_ids.remove_action_ids.report_action_ids.mapped(
            'action_id.id')

        for view_id, view_type in views:
            view_data = result['views'].get(view_type, {})
            toolbar = view_data.get('toolbar')

            if toolbar:
                # Filter out actions that should be removed
                toolbar['action'] = [action for action in toolbar.get('action', []) if
                                     action.get('id') not in server_actions]
                toolbar['print'] = [print_action for print_action in toolbar.get('print', []) if
                                    print_action.get('id') not in report_actions]

        return result

    @api.model
    def get_view(self, view_id=None, view_type='form', **options):
        result = super(BaseModel, self).get_view(view_id, view_type, **options)

        node = etree.fromstring(result['arch'])
        doc = self.env['ir.ui.view']._postprocess_access_rights(node)

        # Check if the user has any access rights management
        access_rights = self.env.user.access_rights_management_ids

        # Hide Chatter if the user has the `hide_chatter` flag enabled
        if view_type == 'form' and access_rights.filtered(lambda x: x.hide_chatter):
            for div in doc.xpath("//chatter"):
                parent = div.getparent()
                if parent is not None:
                    parent.remove(div)

        # The Whole Readonly Access
        if access_rights.filtered(lambda x: x.readonly):
            doc.attrib.update({'create': 'false', 'delete': 'false', 'edit': 'false', 'duplicate': 'false'})
        else:
            # Apply Model-Specific Access Restrictions
            restricted_actions = access_rights.remove_action_ids.filtered(lambda x: x.model_name == result['model'])

            if restricted_actions:
                create, delete, edit, duplicate = 'true', 'true', 'true', 'true'
                for action in restricted_actions:
                    if action.restrict_create:
                        create = 'false'
                    if action.restrict_edit:
                        edit = 'false'
                    if action.restrict_delete:
                        delete = 'false'
                    if action.restrict_duplicate:
                        duplicate = 'false'
                    if action.readonly:
                        create, delete, edit = 'false', 'false', 'false'
                        break  # No need to check further if readonly is set

                doc.attrib.update({'create': create, 'delete': delete, 'edit': edit, 'duplicate': duplicate})

        result['arch'] = etree.tostring(doc, encoding='unicode')
        return result
