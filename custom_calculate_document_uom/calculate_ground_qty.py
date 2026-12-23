import inspect
from odoo.exceptions import ValidationError
from odoo.tools.float_utils import float_round



def calculate_ground_qty(env, product_id, qty, doc_uom, precision=None):
    total_qty = 0.0
    uom_name = ''

    if env and product_id and qty > 0.0 and doc_uom and product_id.inventory_uom_id:
        inventory_uom = product_id.inventory_uom_id

        total_qty = doc_uom._compute_quantity(
            qty,
            inventory_uom,
            rounding_method='HALF-UP'
        )
        uom_name = inventory_uom.name

    if precision is None:
        precision = env.env['decimal.precision'].search([
            ('name', '=', 'Product Unit of Measure')
        ], limit=1).digits or 2

    total_qty = float_round(
        total_qty,
        precision_digits=precision,
        rounding_method='HALF-UP'
    )

    return f"{total_qty:.{precision}f} {uom_name}"