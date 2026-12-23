import inspect
from odoo.exceptions import ValidationError


def get_amount(env, property={}, type='', take_back=False):
    thick = property.get('thickness') if property.get('thickness') else 1
    width = property.get('width') if property.get('width') else 1
    length = property.get('length') if property.get('length') else 1
    density = property.get('density') if property.get('density') else 1
    qty = property.get('qty') if property.get('qty') else 1
    ton_qty = property.get('ton_qty') if property.get('ton_qty') else 0
    amount = 0.0
    amount_1 = 1
    if type not in ['type_1', 'type_2']:
        return 0.0
    if type == 'type_1':
        density = ((density/1000)/1000)/1000
        amount_1 = (thick * width * length * density) / 1000
        amount = amount_1 * qty
    elif type == 'type_2':
        amount_1 = (length * density) / 1000
        amount = amount_1 * qty
    if take_back:
        amount = round(ton_qty/amount_1)
    return amount
