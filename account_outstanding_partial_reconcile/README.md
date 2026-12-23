# Account Outstanding Partial Reconcile

## Overview

This module customizes the Accounting invoice and bill outstanding credits/debits widget in Odoo 18 Enterprise.

By default, clicking **Add** on an outstanding credit or debit immediately reconciles the full available amount. This module changes that behavior so the **Add** button opens a popup wizard first. The user can enter the amount to apply, allowing partial reconciliation directly from the invoice or bill form.

## Features

- Opens a wizard when clicking **Add** in the outstanding credits/debits section.
- Shows the related invoice or bill.
- Shows the selected outstanding move line, payment, or credit note.
- Shows the total outstanding amount.
- Shows the invoice or bill residual amount.
- Provides an editable amount field.
- Validates that the entered amount is greater than zero.
- Validates that the entered amount does not exceed the outstanding amount.
- Validates that the entered amount does not exceed the invoice or bill residual amount.
- Uses standard Odoo full reconciliation behavior when the entered amount equals the full applicable amount.
- Creates an `account.partial.reconcile` record when the entered amount is partial.

## Technical Notes

Odoo 18 uses the frontend component `AccountPaymentField` for the invoice payment/outstanding widget.

The standard **Add** button calls:

```python
account.move.js_assign_outstanding_line(line_id)
```

This module keeps that standard backend method unchanged and patches only the frontend `assignOutstandingCredit(moveId, id)` method. The patched method calls:

```python
account.move.action_open_outstanding_partial_reconcile_wizard(line_id)
```

The wizard then either:

- calls `js_assign_outstanding_line()` for a full reconciliation, or
- creates `account.partial.reconcile` for a partial amount.

## Installation

1. Copy or keep this module under the Odoo custom addons path.
2. Restart Odoo and update the Apps list.
3. Install **Account Outstanding Partial Reconcile**.

For this Docker project, rebuild the web image because addons are copied into the image during build:

```bash
docker compose build web
docker compose up -d
```

Then upgrade or install the module from Apps.

## Author

Innovix Solutions

## License

LGPL-3
