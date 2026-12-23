# Temporary Account Report Filter

This Odoo 18 module adds an account multi-selector to the Unrealized Currency
Gains/Losses report.

## Behavior

- Available accounts are restricted to the account types configured in the
  report's `multi_account_type_selection_ids` field.
- If no account types are configured, Receivable and Payable are used as the
  Odoo-compatible defaults.
- The selector supports autocomplete, multiple selection, and Odoo's standard
  **Search More...** dialog.
- Selected accounts are applied to the report options domain and therefore affect
  the on-screen report, adjustment entry, PDF, and XLSX processing.
- A previously selected account is removed automatically when it no longer belongs
  to the configured account types or has been deprecated.

## Configuration

Open **Accounting > Configuration > Accounting Reports**, select the Unrealized
Currency Gains/Losses report, and configure **Multi Account Types** on the Options
tab.
