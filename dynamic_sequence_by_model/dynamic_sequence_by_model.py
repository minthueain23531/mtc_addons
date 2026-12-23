from datetime import datetime


def get_dynamic_sequence(env, prefix, code):
    """
    Generates a dynamic sequence depends on model and order type like
    PST250700001 (prefix + ordertype short code + YYMM + number),
    with the sequence number continuously incrementing (never resets).

    :param env: Odoo environment
    :param prefix: model prefix 'S', 'P', etc.
    :return: Final formatted string
    """
    ir_sequence = env.env['ir.sequence'].sudo()
    sequence_code = f"dynamic_seq_{prefix}_{code}"

    # Find or create dynamic sequence for this prefix and order type
    sequence = ir_sequence.search([('code', '=', sequence_code)], limit=1)

    if not sequence:
        sequence = ir_sequence.create({
            'name': f"Dynamic Sequence for {prefix} - {code}",
            'code': sequence_code,
            'prefix': f"{prefix}{code}%(fiscal_range)s",
            'padding': 5,
            'number_next': 1,
            'number_increment': 1,
            'implementation': 'no_gap'
        })
        return sequence.next_by_id()

    return ir_sequence.next_by_code(sequence_code)

