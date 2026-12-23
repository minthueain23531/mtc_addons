Posted Landed Cost Correction
=============================

Purpose
-------

This module adds a controlled correction process for posted landed costs in Odoo 18 Enterprise.

Odoo default landed cost follows stock valuation layer remaining quantity. In some business cases, the company wants the landed cost stock portion to follow the current closing inventory quantity instead. This module does not replace Odoo landed cost posting. It prepares a separate correction record after the landed cost is posted.

Menu
----

Inventory > Operations > Landed Cost Corrections

Process
-------

1. Validate a normal Odoo landed cost.
2. The module checks the posted landed cost after Odoo finishes its normal posting.
3. If a difference exists, it creates a Landed Cost Correction record in Prepared state.
4. Users review the prepared correction lines.
5. Users click Validate on the correction record to post the correction journal entry and stock valuation layer.

If the difference is zero, no correction record is created.

Calculation
-----------

For each incoming GRN move in the posted landed cost::

    Difference Qty = Current Closing Qty - Odoo Default Remaining Qty
    Unit Landed Cost = Additional Landed Cost / GRN Qty
    Correction Value = Difference Qty * Unit Landed Cost

Positive correction value::

    Dr Stock Valuation
        Cr COGS / Expense

Negative correction value::

    Dr COGS / Expense
        Cr Stock Valuation

The module also creates a stock valuation layer with::

    quantity = 0
    value = correction value
    stock_move_id = original GRN move
    stock_landed_cost_id = selected landed cost
    lc_posted_correction_id = correction record

Auto Preparation
----------------

The module inherits stock.landed.cost.button_validate().

After the normal Odoo validation succeeds, the module automatically prepares a correction record only when:

- the landed cost is posted,
- no prepared/done correction already exists for that landed cost,
- at least one correction line is created,
- total absolute correction value is not zero.

The correction is prepared only. It is not automatically posted.

Notifications
-------------

A new group is added: Landed Cost Correction Notifications.

Active users in this group are subscribed to the auto-created correction record and receive an inbox notification when a correction is automatically prepared.

Important: users must be added to this group. If a user is not in the group, they will not receive the notification.

Security
--------

- Stock Managers can read, create, edit, validate, and delete correction records.
- Users in Landed Cost Correction Notifications can read correction records and lines.

Tracking
--------

The correction form uses chatter tracking for important fields, including:

- Date
- State
- Posted Landed Cost
- Company
- Journal
- Journal Entry
- Total Correction Value
- Absolute Correction Value
- Notes

Lot and Serial Handling
-----------------------

Correction lines are split by lot/serial only when the product is valuation-by-lots enabled (`product.lot_valuated`). Closing quantity is calculated for the same product, destination location, company, and lot.

If the product is tracked by lots/serials but is not valuation-by-lots enabled, the correction is calculated as a single product/location line. In that case the module does not split correction lines by lot, because Odoo valuation is not maintained per lot.

For no-tracking products, the correction is calculated by product and destination location.

Performance Notes
-----------------

- Correction lines are batch-created.
- Closing quantity uses stock.quant._read_group() aggregation instead of loading every quant record.
- The landed cost validation hook only creates a correction when a non-zero difference exists.

Operational Notes
-----------------

Before posting a correction, review:

- correction value,
- stock valuation account,
- COGS/expense account,
- product and lot/serial lines,
- current closing quantity.

Backdated stock moves after a correction may change the business assumption behind the correction. If backdated operations are allowed, accounting should review whether a reversal or new correction is needed.

Technical Files
---------------

- models/landed_cost_correction.py
- views/landed_cost_correction_views.xml
- security/security.xml
- security/ir.model.access.csv
- data/ir_sequence_data.xml