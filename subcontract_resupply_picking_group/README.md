# Subcontract Resupply Picking Group

`subcontract_resupply_picking_group` consolidates compatible subcontracting
resupply transfers generated from one purchase order into a single stock
picking.

The module is designed for Odoo 18 and extends the standard
`mrp_subcontracting_purchase` workflow without modifying Odoo core files.

## Business Requirement

By default, a purchase order containing multiple subcontracted finished
products can generate one resupply transfer for each subcontracting
manufacturing order:

```text
Purchase Order
|-- Resupply Transfer 1 (components for FG-1)
|-- Resupply Transfer 2 (components for FG-2)
`-- Receipt
    |-- FG-1
    `-- FG-2
```

This module consolidates compatible resupply transfers:

```text
Purchase Order
|-- Resupply Transfer
|   |-- Component moves for FG-1
|   `-- Component moves for FG-2
`-- Receipt
    |-- FG-1
    `-- FG-2
```

Only the picking documents are consolidated. Component stock moves remain
separate and retain their original manufacturing and procurement links.

## Features

- Groups resupply transfers created from the same purchase order.
- Keeps raw-material stock moves separate.
- Keeps a common raw material split when it belongs to different finished
  products or procurement groups.
- Preserves the procurement group of every stock move.
- Updates existing stock move lines to the consolidated picking.
- Protects a shared resupply transfer when one related subcontracting
  manufacturing order is cancelled.
- Does not change the finished-product receipt grouping behavior.
- Does not modify standard Odoo source code.

## Grouping Conditions

Resupply transfers are consolidated only when all of the following values are
the same:

- Purchase order
- Company
- Operation type
- Source location
- Destination/subcontractor location
- Subcontractor/partner

Transfers in `Done` or `Cancelled` state are not consolidated.

## Dependencies

- `mrp_subcontracting_purchase`

The dependency installs the required standard Manufacturing, Purchase, and
Inventory dependencies.

## Installation

1. Copy the module into a configured custom addons directory.
2. Restart the Odoo service.
3. Update the Apps list.
4. Search for **Subcontract Resupply Picking Group**.
5. Install the module.

Command-line installation example:

```powershell
python odoo-bin -c path\to\odoo.conf -d database_name `
    -i subcontract_resupply_picking_group --stop-after-init
```

## Configuration

No module-specific configuration is required.

The standard subcontracting configuration must already be completed:

1. Enable **Subcontracting** in Manufacturing settings.
2. Configure the finished product with a subcontracting BoM.
3. Assign the subcontractor on the BoM and as a product vendor.
4. Enable **Resupply Subcontractor on Order** on every component that the
   company supplies.

## Usage

1. Create a purchase order for one subcontractor.
2. Add two or more subcontracted finished products.
3. Confirm the purchase order.
4. Open the **Resupply** smart button.
5. Verify that compatible component moves are contained in one resupply
   transfer.
6. Process the resupply transfer and finished-product receipt using the
   standard Odoo workflow.

## Technical Design

Standard Odoo creates a procurement group for each subcontracting manufacturing
order. The module links those groups to their common receipt and uses that
receipt as an additional picking-assignment key. Compatible component moves are
therefore assigned to the same resupply picking when it is first created.

No extra resupply picking is created and deleted, so the customization does
not consume unused transfer sequence numbers.

The shared picking does not own an individual manufacturing order's
procurement group. Each stock move keeps its original `group_id`, preserving
traceability between the component demand and its subcontracting manufacturing
order.

The stored `subcontract_resupply_purchase_id` field identifies the purchase
order represented by a consolidated resupply picking and supports safe
cancellation handling.

## Performance

The consolidation runs only after the standard subcontracting production
creation process. Recordsets are prefetched by the ORM, and component moves
are reassigned in batches by procurement group instead of one database write
per component move.

The implementation does not add scheduled jobs, computed stored fields, or
global searches to normal stock operations.

## Automated Tests

The included test verifies:

- A purchase order with two subcontracted finished products creates one
  receipt.
- The same purchase order creates one consolidated resupply transfer.
- Component stock moves remain separate.
- Stock moves retain separate procurement groups.
- Cancelling one related subcontracting manufacturing order does not cancel
  the shared resupply transfer required by another order line.

Run the module test with:

```powershell
python odoo-bin -c path\to\odoo.conf -d test_database `
    -u subcontract_resupply_picking_group `
    --test-enable `
    --test-tags /subcontract_resupply_picking_group `
    --stop-after-init --no-http
```

## One-time Legacy Data Consolidation

The module includes `scripts/consolidate_old_resupplies.py` for purchase orders
whose resupply pickings were created before this module was installed. The
script uses the Odoo ORM and is a dry run by default. It can run before the
module is installed; module-specific traceability fields are populated only
when those fields are available in the target database registry.

Set the purchase order database ID. Picking database IDs are optional; when
omitted, all open resupply pickings belonging to the purchase order are
selected. Supplying both parameters gives the safest and most explicit scope.

Dry-run example:

```powershell
$env:RESUPPLY_PO_ID = '635'
$env:RESUPPLY_PICKING_IDS = '2158,2159'
Get-Content .\scripts\consolidate_old_resupplies.py | `
    python odoo-bin shell -c path\to\odoo.conf -d database_name --no-http
```

After reviewing the preview, execute with:

```powershell
$env:RESUPPLY_EXECUTE = '1'
Get-Content .\scripts\consolidate_old_resupplies.py | `
    python odoo-bin shell -c path\to\odoo.conf -d database_name --no-http
```

Safety rules:

- Only open pickings are accepted; `Done` and `Cancelled` pickings are rejected.
- Every selected picking must belong to the supplied purchase order.
- Company, operation type, locations and subcontractor must match.
- Picked move lines and package processing are rejected.
- Existing reservations are released through the standard ORM and restored
  on the consolidated picking when required.
- The oldest selected picking is retained as the master document.
- Empty donor pickings are cancelled, not deleted, to preserve the audit trail.
- Existing transfer references and sequence values are not renumbered.
- Execute mode checks the resulting move ownership and donor states, then
  explicitly commits the Odoo shell transaction. Any exception before that
  point leaves the transaction uncommitted.

### Windows / PyCharm Terminal Helper

For the configured local MTC environment, run the PowerShell helper from the
module directory. It is a dry run unless `-Execute` is supplied:

```powershell
.\scripts\run_consolidate_old_resupplies.ps1 `
    -PoId 500 `
    -PickingIds 1801,1802,1803 `
    -Database 'v18e_mtc_06_dup_01'
```

After reviewing the preview, execute the same scope with:

```powershell
.\scripts\run_consolidate_old_resupplies.ps1 `
    -PoId 500 `
    -PickingIds 1801,1802,1803 `
    -Database 'v18e_mtc_06_dup_01' `
    -Execute
```

The database is a required parameter to prevent accidental execution against
the wrong database. The helper defaults to `mtc.conf` and the local Odoo 18
paths. Use `-PythonPath`, `-OdooBinPath`, or `-ConfigPath` to override them.

## Compatibility

- Odoo 18.0 Enterprise
- Module version: `18.0.1.0.2`

## License

LGPL-3
