# Stock Back Date Module

This module is designed to handle Back Date For Both Valuation & Accounting Entries.

## Features
- Effective date on stock transfers.
- Effective date on inventory adjustments and physical inventory operations.
- Consistent dates on stock moves, move lines, valuation layers, and valuation journal entries.
- Company-specific authorization expiry.
- Current-month or current-year backdate restrictions.
- Accounting lock-date validation before the stock operation is completed.
- Effective-date propagation to subcontract MO raw and finished valuation layers.

## Important valuation note
The module preserves the valuation calculated by Odoo when the operation is validated.
It does not rebuild historical FIFO or AVCO layers. Backdated operations should therefore
be entered in chronological order whenever the product cost method depends on transaction
sequence.

## Installation
Place the module in your custom addons folder and update the app list.

## Company
-------
* Innovix Solutions

## Usage
- Go to Inventory > Internal Stock Operations to start using the module.

## Dependencies
- `stock`, `stock_account`
