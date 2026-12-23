# -*- coding: utf-8 -*-
"""One-time Odoo shell script for consolidating legacy resupply pickings.

Required environment variable:
    RESUPPLY_PO_ID=635

Optional environment variables:
    RESUPPLY_PICKING_IDS=2158,2159
    RESUPPLY_EXECUTE=1

The script is a dry run unless RESUPPLY_EXECUTE is exactly ``1``.
Run it through ``odoo-bin shell`` so that the global ``env`` is available.
"""

import os

from odoo.exceptions import UserError


OPEN_STATES = {
    'draft',
    'confirmed',
    'waiting',
    'partially_available',
    'assigned',
}


def _integer_parameter(name, required=False):
    value = os.environ.get(name, '').strip()
    if not value:
        if required:
            raise UserError("Missing required environment variable: %s" % name)
        return False
    try:
        result = int(value)
    except ValueError as error:
        raise UserError("%s must be an integer." % name) from error
    if result <= 0:
        raise UserError("%s must be greater than zero." % name)
    return result


def _picking_ids_parameter():
    value = os.environ.get('RESUPPLY_PICKING_IDS', '').strip()
    if not value:
        return []
    try:
        picking_ids = [int(item.strip()) for item in value.split(',')]
    except ValueError as error:
        raise UserError(
            "RESUPPLY_PICKING_IDS must contain comma-separated integers."
        ) from error
    if any(picking_id <= 0 for picking_id in picking_ids):
        raise UserError("Every picking ID must be greater than zero.")
    if len(picking_ids) != len(set(picking_ids)):
        raise UserError("RESUPPLY_PICKING_IDS contains duplicate IDs.")
    return picking_ids


def _compatibility_key(picking):
    return (
        picking.company_id.id,
        picking.picking_type_id.id,
        picking.location_id.id,
        picking.location_dest_id.id,
        picking.partner_id.id,
    )


def _get_receipt(purchase, resupplies):
    receipt_moves = purchase.order_line.move_ids.filtered(
        lambda move: move.picking_id
        and move.picking_id not in resupplies
        and move.picking_id.picking_type_id.code == 'incoming'
        and move.state != 'cancel'
    )
    receipts = receipt_moves.picking_id
    if len(receipts) != 1:
        raise UserError(
            "Expected exactly one active receipt for PO %s; found %s (%s)."
            % (purchase.display_name, len(receipts), ', '.join(receipts.mapped('name')))
        )
    return receipts


def _validate(purchase, all_resupplies, selected):
    if len(selected) < 2:
        raise UserError("Select at least two resupply pickings to consolidate.")

    invalid = selected - all_resupplies
    if invalid:
        raise UserError(
            "These pickings are not resupplies of PO %s: %s"
            % (purchase.display_name, ', '.join(invalid.mapped('name')))
        )

    invalid_states = selected.filtered(lambda picking: picking.state not in OPEN_STATES)
    if invalid_states:
        details = ', '.join(
            "%s [%s]" % (picking.name, picking.state)
            for picking in invalid_states
        )
        raise UserError("Only open resupply pickings can be consolidated: %s" % details)

    keys = {_compatibility_key(picking) for picking in selected}
    if len(keys) != 1:
        raise UserError(
            "Selected pickings must have the same company, operation type, "
            "source, destination and subcontractor."
        )

    picked_lines = selected.move_line_ids.filtered('picked')
    if picked_lines:
        raise UserError(
            "Picked move lines already exist. Complete or reset these pickings first: %s"
            % ', '.join(picked_lines.picking_id.mapped('name'))
        )

    package_levels = selected.mapped('package_level_ids')
    if package_levels:
        raise UserError(
            "Package processing already exists on the selected pickings; "
            "automatic consolidation was stopped."
        )


def _print_preview(purchase, selected, master, receipt, execute):
    print("\nLegacy subcontract resupply consolidation")
    print("Mode       : %s" % ("EXECUTE" if execute else "DRY RUN"))
    print("PO         : %s (ID %s)" % (purchase.display_name, purchase.id))
    print("Receipt    : %s (ID %s)" % (receipt.name, receipt.id))
    print("Master     : %s (ID %s)" % (master.name, master.id))
    print("Pickings   :")
    for picking in selected.sorted('id'):
        print(
            "  - %s (ID %s, state %s, moves %s)"
            % (picking.name, picking.id, picking.state, len(picking.move_ids))
        )
    print("Moves after consolidation: %s" % len(selected.move_ids))


def consolidate_legacy_resupplies(odoo_env):
    purchase_id = _integer_parameter('RESUPPLY_PO_ID', required=True)
    requested_ids = _picking_ids_parameter()
    execute = os.environ.get('RESUPPLY_EXECUTE', '').strip() == '1'

    purchase = odoo_env['purchase.order'].browse(purchase_id).exists()
    if not purchase:
        raise UserError("Purchase order ID %s does not exist." % purchase_id)

    all_resupplies = purchase._get_subcontracting_resupplies().exists()
    selected = (
        odoo_env['stock.picking'].browse(requested_ids).exists()
        if requested_ids
        else all_resupplies.filtered(lambda picking: picking.state in OPEN_STATES)
    )
    selected = selected.sorted('id')
    _validate(purchase, all_resupplies, selected)

    master = selected[0]
    donors = selected - master
    receipt = _get_receipt(purchase, all_resupplies)
    _print_preview(purchase, selected, master, receipt, execute)

    if not execute:
        print("\nNo data changed. Set RESUPPLY_EXECUTE=1 after checking this preview.")
        return

    should_reassign = any(
        picking.state in ('assigned', 'partially_available')
        for picking in selected
    )
    movable_moves = selected.move_ids.filtered(
        lambda move: move.state not in ('done', 'cancel')
    )
    movable_moves._do_unreserve()

    donor_moves = donors.move_ids
    donor_moves.write({'picking_id': master.id})

    # These traceability fields are supplied by this module, but the script is
    # also intended for legacy databases where the module is not installed
    # yet.  Keep the consolidation independent from those optional fields.
    receipt_groups = donor_moves.group_id | master.move_ids.group_id
    if 'subcontract_resupply_receipt_id' in receipt_groups._fields:
        receipt_groups.write({'subcontract_resupply_receipt_id': receipt.id})

    master_values = {}
    if 'subcontract_resupply_purchase_id' in master._fields:
        master_values['subcontract_resupply_purchase_id'] = purchase.id
    if 'subcontract_resupply_receipt_id' in master._fields:
        master_values['subcontract_resupply_receipt_id'] = receipt.id
    if master_values:
        master.write(master_values)

    donors.action_cancel()
    master.action_confirm()
    if should_reassign:
        master.action_assign()

    master.message_post(body=(
        "Legacy subcontract resupply consolidation completed. "
        "Merged picking references: %s"
        % ', '.join(selected.mapped('name'))
    ))
    for donor in donors:
        donor.message_post(body=(
            "Legacy resupply moves consolidated into %s (ID %s) for PO %s."
            % (master.name, master.id, purchase.display_name)
        ))

    odoo_env.flush_all()
    if donor_moves.filtered(lambda move: move.picking_id != master):
        raise UserError(
            "Post-consolidation check failed: not every donor move belongs "
            "to the master picking. No changes were committed."
        )
    if donors.filtered('move_ids'):
        raise UserError(
            "Post-consolidation check failed: a donor picking still contains "
            "stock moves. No changes were committed."
        )
    if donors.filtered(lambda picking: picking.state != 'cancel'):
        raise UserError(
            "Post-consolidation check failed: a donor picking was not "
            "cancelled. No changes were committed."
        )

    # Odoo's interactive shell does not persist the transaction implicitly.
    # Commit only after every mutation and post-condition has succeeded.
    odoo_env.cr.commit()

    print("\nConsolidation completed and COMMITTED successfully.")
    print("Result     : %s now contains %s moves" % (master.name, len(master.move_ids)))
    print("Donors     : %s" % ', '.join(donors.mapped('name')))


consolidate_legacy_resupplies(env)
