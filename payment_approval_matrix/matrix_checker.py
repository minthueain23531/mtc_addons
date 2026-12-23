import inspect
from odoo.exceptions import ValidationError


def get_matrix_checker(env, amount=0.0, currency_id=None, date=None, method=''):
    for rec in env:
        if 'Rejected' in rec.approval_status:
            raise ValidationError('Your Record is already Rejected. Please contact to the administrator.')
        if not env._context.get('rollback') and rec.approval_status != 'Done':
            val = {
                'amount': amount or 0.0,
                'currency_id': currency_id,
                'date': date,
                'model': env._name,
                'method': str(method),
                'res_id': rec.id,
                'mode': 'request',
            }
            res = rec.env['payment.approval.matrix'].check(val)
            if res:
                if res.get('result') and res.get('result') == 'fail':
                    raise ValidationError(res['msg'])
                else:
                    return res
def get_matrix_sent(env, amount=0.0, currency_id=None, date=None, method=''):
    for rec in env:
        val = {
                'amount': amount or 0.0,
                'currency_id': currency_id,
                'date': date,
                'model': env._name,
                'method': str(method),
                'res_id': rec.id,
                'mode': 'only_status',
        }
        status = rec.env['payment.approval.matrix'].check(val)
        if status.get('approval_id'):
            status['approval_id'].send_to_approval_mail(rec.id, rec._name)
def get_approved_info(env):
    if not env:
        return {}
    return env.env['payment.approval'].search([('res_id', '=', env.id), ('model', '=', env._name)])

def create_to_approve_matrix(env, amount=0.0, currency_id=None, date=None, method=''):
    for rec in env:
        if rec.ids:
            val = {
                    'amount': amount or 0.0,
                    'currency_id': currency_id,
                    'date': date,
                    'model': env._name,
                    'method': str(method),
                    'res_id': rec.id,
                    'mode': 'get_to_approve_info',
            }
            check_rec = rec.env['payment.approval.matrix'].check(val)
            if check_rec:
                check_rec = check_rec[0]
                rec.write({
                    'show_approval_line': [
                        (0, 0, {
                            "user_ids": [(6, 0, line.user_ids.ids)],
                            "level": line.level,
                            "model": env._name,
                            "res_id": rec.id,
                        })
                        for line in check_rec.line_ids
                    ]
                })

