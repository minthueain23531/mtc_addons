# V18E Account Reports Custom

This Odoo 18 Enterprise module customizes the exchange-rate selection used by
the **Unrealized Currency Gains/Losses** report and its Adjustment Entry.

## Exchange-rate selection

For each foreign currency that is present in the report transactions:

1. Use the exchange rate whose date exactly matches the selected **As of Date**.
2. If no exact rate exists, use the latest available rate up to the last day of
   the selected month. This preserves Odoo's historical-rate fallback when the
   selected month contains no rate.
3. If a currency has no rate history at all, keep Odoo's non-blocking default so
   opening the report is never interrupted by a missing-rate validation dialog.

Company-specific rates take priority over global rates when both exist on the
selected effective date. Rates are normalized against the active company's
currency in the same direction as Odoo:

    1 Company Currency = X Foreign Currency

## Manual rates

- A rate entered manually in the report's **Exchange Rates** filter takes priority
  while the As of Date remains unchanged.
- Changing the As of Date discards rates entered for the previous date and loads
  the applicable system rates for the new date.
- **Reset to Odoo's Rate** restores the applicable exact or month-end fallback
  rate.

## Audit display

- The Exchange Rates dropdown displays the effective **Rate Date** or
  **Rate Source: Manual**.
- Currency group lines include the same source information, so it is available in
  the on-screen report, PDF, and XLSX output.
- The Adjustment Entry preview and resulting journal line label include the rate
  and its effective source date, or identify the source as Manual.

## Scope

- Existing posted Adjustment Entries are not recalculated or modified.
- The customization applies when a report is loaded/reloaded or a new Adjustment
  Entry is generated.
- Odoo's standard Exchange Rates dropdown continues to display all active
  currencies. Missing rates do not block the report from opening.

## Dependencies

- `account_reports_custom`
- `account_report_internal`

## Tests

Automated tests cover exact-date priority, month-end fallback, non-blocking
missing rates, manual-rate preservation, and manual-rate reset after an As of
Date change.
