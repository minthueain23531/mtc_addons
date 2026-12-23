Purchase Stock Price Revaluation
=================================

This Odoo 18 module creates a controlled purchase stock revaluation document
for packing-list vendor bills. Posting a qualifying bill creates a **Draft**
revaluation only; accounting is posted later through the document workflow.

Workflow
--------

1. Post a vendor bill created from a Packing List.
2. Odoo creates one Draft revaluation for that bill and calculates its lines.
3. Review product/location quantities and, when necessary, adjust COGS Qty with
   a mandatory reason.
4. Submit the document.
5. Validate it to post one journal entry containing every product/location line.

The normal states are ``Draft -> Submitted -> Validated``. Submitted documents
may be reset to Draft. A document may also be cancelled; validated documents
are reversed and retained for the audit trail rather than deleted.

Header and line records are protected by multi-company record rules and are
available only for companies enabled in the current user's Allowed Companies.

Manual mode supports one posted bill and multiple completed GRN/RGRN pickings.
It posts each product's complete Difference to the COGS Shortage Account against
the Stock Input Account. It does not split by location, create valuation layers,
or change product cost. Auto mode obtains completed GRN/RGRN pickings from the
bill's Packing List and uses the location-based Closing/COGS allocation below.
One vendor bill has one current revaluation document. Reposting a reset or
cancelled bill creates a new document while retaining the cancelled history.

Bill reset and cancellation
---------------------------

Resetting a posted vendor bill to draft or cancelling it cancels the current
revaluation document using the action date.  A posted revaluation journal entry
is preserved for the audit trail and a posted opposite journal entry is created.
Every valuation layer created by the revaluation receives a zero-quantity layer
with the opposite value.  Repeating the cancellation does not create duplicate
reversals.  Posting the bill again creates a new draft revaluation document;
cancelled documents remain available as history.

Calculation
-----------

For each product::

    Bill Total Amount = sum of eligible Invoice Line price_subtotal values
    GRN Total Cost    = total value of the selected GRN/RGRN valuation layers
    Difference        = Bill Total Amount - GRN Total Cost

``price_subtotal`` is Odoo's discounted, tax-excluded invoice-line amount in
the bill currency. Bill and GRN quantities are displayed for comparison. GRN
cost is not matched or prorated to Bill Qty.

Revaluation lines are created only for the company-owned internal/transit
locations present on the selected GRN/RGRN moves. Other locations holding the
same product do not create extra lines. Closing and COGS quantities for each
selected location still include all relevant completed movements up to the bill
date.

Quantities use the bill date as the historical cutoff::

    Closing Qty by location = movements into the internal/transit location
                            - movements out of that location

    System COGS Qty by location = internal/transit -> customer
                                - customer -> internal/transit returns

Internal transfers reduce the selected source location. A destination is shown
only when that location is also present on the selected GRN/RGRN moves. Internal
transfers never become COGS.

If total Closing Qty is greater than or equal to Total GRN Qty, the complete
difference is assigned to Closing Inventory and no COGS transaction is made.
When both types apply::

    Closing Amount = Difference * (Total Closing Qty / Total GRN Qty)
    COGS Amount    = Difference - Closing Amount

If only one type applies, that type receives the complete difference. Zero
amounts do not create accounting lines. Negative differences reverse debit and
credit directions.

Accounting configuration
------------------------

Configure these fields on every participating Product Category:

* Stock Valuation Account: Closing Inventory
* Stock Input Account: Goods In Transit / offset
* Stock Output Account: Auto-mode COGS adjustment
* COGS Shortage Account: Manual-mode P&L adjustment only
* Stock Journal

All products on one revaluation must use the same Stock Journal because the
document posts one journal entry.

The module supports Standard Price, Average Cost, and FIFO. Closing adjustments
create zero-quantity valuation layers. AVCO and FIFO cost data is updated from
the closing adjustment; Standard Price itself remains unchanged.

Odoo's native purchase price-difference processing is suppressed only for
eligible packing-list bill lines, preventing duplicate valuation. Other bills
continue to use standard Odoo behavior.

Dependencies
------------

* ``purchase_stock``
* ``stock_packing_list_bill`` (and its ``stock_packing_lists`` dependency)

The dependency modules are used as-is and are not modified by this addon.
