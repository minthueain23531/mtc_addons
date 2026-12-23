# Migration Custom

This Odoo addon backfills purchase sequence type values on existing purchase
documents after installation.

## What it migrates

The post-install hook copies `purchase_sequence_type_id` from the related
purchase requisition to:

- Purchase orders linked to the requisition.
- Packing lists linked to those purchase orders.
- Stock pickings linked to those packing lists.

Each update only fills records whose purchase sequence type is currently empty
and whose related requisition has a value. Existing non-empty values are
preserved. The hook logs the number of updated records for each document type.

## Installation

Install **Migration Custom** after its manifest dependencies are available:
`purchase_internal`, `stock_packing_lists`, and
`innovix_purchase_supplier_comparison`. The backfill runs through the Odoo
`post_init_hook` during installation.

The migration does not run automatically on module upgrade. Re-running it
manually is safe for already populated rows, because it only updates empty
values.
