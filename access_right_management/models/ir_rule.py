from odoo import api, fields, models, tools, _
from odoo.tools import config
from odoo.osv import expression
from odoo.tools.safe_eval import safe_eval


class IrRule(models.Model):
    _inherit = 'ir.rule'

    @api.model
    @tools.conditional(
        'xml' not in config['dev_mode'],
        tools.ormcache('self.env.uid', 'self.env.su', 'model_name', 'mode',
                       'tuple(self._compute_domain_context_values())'),
    )
    def _compute_domain(self, model_name, mode="read"):
        res = super(IrRule, self)._compute_domain(model_name, mode)
        read_value = self._check_access_rights_management()

        if not read_value:
            return res

        model_list = self._get_excluded_models()
        if self._should_process_for_user(model_name, model_list):
            domain_list = self._compute_domain_for_user(model_name)
            if domain_list:
                return expression.OR(domain_list)

        return res

    def _check_access_rights_management(self):
        """Check if 'access_right_management' is installed and active."""
        self._cr.execute("SELECT state FROM ir_module_module WHERE name='access_right_management'")
        data = self._cr.fetchone() or False

        self._cr.execute("SELECT id FROM ir_module_module WHERE state IN ('to upgrade', 'to remove','to install')")
        all_data = self._cr.fetchone() or False

        if data and data[0] != 'installed':
            return False
        return True

    def _get_excluded_models(self):
        """Return the list of models that should be excluded from domain computation."""
        return [
            'mail.activity', 'res.users.log', 'res.users',
            'mail.channel', 'mail.alias', 'bus.presence', 'res.lang'
        ]

    def _should_process_for_user(self, model_name, model_list):
        """Check if the domain computation should proceed for the current user and model."""
        if self.env.user.id and model_name not in model_list:
            return True
        return False

    def _compute_domain_for_user(self, model_name):
        """Compute the domain based on user-specific access domains."""
        domain_list = []
        model_numeric_id = self._get_model_numeric_id(model_name)

        if model_numeric_id:
            access_domain_ids = self._get_access_domain_ids(model_numeric_id)
            if access_domain_ids:
                domain_list.extend(self._generate_domain_for_access(access_domain_ids, model_name))

        return domain_list

    def _get_model_numeric_id(self, model_name):
        """Fetch the numeric ID for a model."""
        self._cr.execute("SELECT id FROM ir_model WHERE model=%s", (model_name,))
        result = self._cr.fetchone()
        return result and result[0] or False

    def _get_access_domain_ids(self, model_numeric_id):
        """Get the access domains for the current user and model."""
        self._cr.execute("""
            SELECT dm.id
            FROM access_domain as dm
            WHERE dm.model_id=%s
            AND dm.access_rights_management_id IN (
                SELECT am.id
                FROM access_rights_management as am
                WHERE active='t' AND am.id IN (
                    SELECT amusr.access_rights_management_id
                    FROM access_management_users_rel as amusr
                    WHERE amusr.user_id=%s
                )
            )
        """, [model_numeric_id, self.env.user.id])

        return self.env['access.domain'].browse(row[0] for row in self._cr.fetchall())

    def _generate_domain_for_access(self, access_domain_ids, model_name):
        """Generate the domain for each access domain."""
        domain_list = []
        eval_context = self._eval_context()

        for access in access_domain_ids.sudo():
            dom = safe_eval(access.domain, eval_context) if access.domain else []
            if dom:
                dom = expression.normalize_domain(dom)
                for dom_tuple in dom:
                    left_user = False
                    left_value, operator_value, right_value = dom_tuple
                    left_value_split_list = left_value.split('.')
                    model_string = model_name
                    for field in left_value_split_list:
                        field_type = self.env[model_string].fields_get()[field]['type']
                        if field_type in ['many2one', 'many2many', 'one2many']:
                            model_string = self.env[model_string].fields_get()[field]['relation']
                            if model_string == 'res.users':
                                left_user = True
                    if left_user:
                        self._update_user_in_domain(right_value, operator_value)

                    domain_list.append(dom)

        return domain_list

    def _update_user_in_domain(self, right_value, operator_value):
        """Update the domain if the user is involved in the condition."""
        if operator_value in ['in', 'not in']:
            if isinstance(right_value, list) and 0 in right_value:
                zero_index = right_value.index(0)
                right_value[zero_index] = self.env.user.id