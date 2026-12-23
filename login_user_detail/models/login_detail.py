from odoo import fields, models


class LoginDetail(models.Model):
    """ Class for the model login_detail contains fields related to
     the model."""
    _name = 'login.detail'
    _description = 'Login Detail'

    name = fields.Char(string="User Name", help="Name of logged in user")
    date_time = fields.Datetime(
        string="Login Date And Time",
        default=lambda self: fields.datetime.now(),
        help="Date and time of log in")
    ip_address = fields.Char(string="IP Address", help="IP address of login")
    user_agent = fields.Text(string="User Agent", help="User agent")
    login_email = fields.Char(string="Login Email", required=True, index=True)
    device_type = fields.Char(string="Device Type")
    browser = fields.Char(string="Browser")
    os = fields.Char(string="Operating System")