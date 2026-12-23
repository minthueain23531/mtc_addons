"""Transfer the non-stored base total and its view to the UOM addon.

Upgrade purchase_internal and custom_calculate_document_uom together.
The view is inactive only between this pre-migration and UOM XML loading,
so purchase_internal can validate views before the UOM fields are loaded.
"""


def migrate(cr, version):
    target = 'custom_calculate_document_uom'
    for name, model in (
        ('po_landed_cost_inherit_view', 'ir.ui.view'),
        ('field_purchase_order__total_qty_by_base', 'ir.model.fields'),
    ):
        cr.execute(
            "SELECT id, res_id FROM ir_model_data "
            "WHERE module = 'purchase_internal' AND name = %s AND model = %s",
            (name, model),
        )
        old = cr.fetchone()
        if not old:
            continue
        cr.execute(
            "SELECT id, res_id FROM ir_model_data WHERE module = %s AND name = %s",
            (target, name),
        )
        existing = cr.fetchone()
        if existing and existing[1] != old[1]:
            raise RuntimeError('Conflicting XML ID while moving %s.%s' % (target, name))
        if existing:
            cr.execute('DELETE FROM ir_model_data WHERE id = %s', (old[0],))
        else:
            cr.execute(
                'UPDATE ir_model_data SET module = %s, noupdate = false WHERE id = %s',
                (target, old[0]),
            )
        if model == 'ir.ui.view':
            cr.execute('UPDATE ir_ui_view SET active = false WHERE id = %s', (old[1],))
