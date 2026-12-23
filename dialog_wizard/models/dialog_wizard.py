import logging
from odoo import api, fields, models
import re

_logger = logging.getLogger(__name__)


class DialogBoxWizard(models.TransientModel):
	""" Wizard for dialog box
	"""
	_name = 'dialog.box.wizard'
	_description = 'Dialog Box Wizard'

	message = fields.Text('Message')
	mode = fields.Selection([
		('ok', 'OK only'),
		('yes_no', 'Yes / No'),
		('cancel_confirm', 'Cancel / Confirm'),
		], 'Mode', default='cancel_confirm')
	action = fields.Text('Action', help='Use self as reference for call')
	name = fields.Char('Name')
	confirm_text = fields.Boolean('Confirm Text')

	@api.onchange('name')
	def set_data_to_action(self):
		if self.name:
			txt = self.action
			# Add the new context key-value pair
			txt = re.sub(
				r'with_context\((\{.*?\})\)',
				lambda match: f"with_context({match.group(1)[:-1]}, 'name': '{self.name}'{{}})".replace("{}", "}"),
				txt
			)
			self.action = txt

	@api.model
	def open_dialog(self, message, action, title, mode='cancel_confirm', confirm_text=False):
		""" Open dialog box procedure
		"""
		# Create record
		current = self.create({
			'message': message,
			'mode': mode,
			'action': action,
			'confirm_text': confirm_text,
			})

		return {
			'type': 'ir.actions.act_window',
			'name': title,
			'view_type': 'form',
			'view_mode': 'form',
			'res_id': current.id,
			'res_model': 'dialog.box.wizard',
			# 'view_id': view_id, # False
			'views': [(False, 'form')],
			'domain': [],
			'context': self.env.context,
			'target': 'new',
			'nodestroy': False,
			'flags': {
				'form': {'action_buttons': False},
				}
			}
			
	def action_go(self):
		""" Event for button done
		"""
		return eval(self.action)
