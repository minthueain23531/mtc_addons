import logging
from itertools import chain
from odoo.http import request
from odoo import api, models
from user_agents import parse

_logger = logging.getLogger(__name__)
USER_PRIVATE_FIELDS = ['password']
concat = chain.from_iterable


class ResUsers(models.Model):
    """ Inherits 'res.users' to add custom functionality for logging the login
    details of user. """
    _inherit = 'res.users'

    @api.model
    def _check_credentials(self, password, user_agent_env):
        """ Check user credentials during login and log the login details."""
        result = super(ResUsers, self)._check_credentials(
            password, user_agent_env)
        ip_address = request.httprequest.environ['REMOTE_ADDR']
        user_agent_str = request.httprequest.headers.get('User-Agent')
        user_agent = parse(user_agent_str or "")
        device_type = (
            'Mobile' if user_agent.is_mobile else
            'Tablet' if user_agent.is_tablet else
            'PC' if user_agent.is_pc else
            'Bot' if user_agent.is_bot else
            'Unknown'
        )
        vals = {
            'name': self.name,
            'ip_address': ip_address,
            'login_email': self.login,
            'device_type': device_type,
            'browser': user_agent.browser.family,
            'os': user_agent.os.family,
            'user_agent': user_agent
        }
        self.env['login.detail'].sudo().create(vals)
        return result
