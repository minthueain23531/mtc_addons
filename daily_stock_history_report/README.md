# Daily Stock History Report

This Odoo addon provides a wizard for reviewing stock movements by day, product,
and internal location. It generates an HTML preview and an XLSX download.

## Requirements

Install the addon and its dependencies from `__manifest__.py`. The report also
relies on custom fields and models supplied by those dependencies, including
inventory quantities, inventory adjustments, purchase sequence types, request
types, and material usage move lines.

## Usage

Open **Inventory → Reporting → Daily Stock History Report**, then set:

- **From Date / To Date**: inclusive reporting period.
- **Main Category / Group Category / Sub Category**: optional category filters.
- **Products**: optional product filter.
- **Locations**: optional internal-location filter. If left empty, all internal
  locations are included.

Choose **View** for the browser preview or **Print XLSX** to download the
spreadsheet.

## Report contents

The report includes product and location details, opening stock, daily inbound
and outbound quantities, inventory-UoM quantities, balance quantities, and the
product's allowed-UoM conversion formula. Movement categories include local and
overseas receipts, returns, transfers, subcontract movements, material usage,
delivery orders, and inventory adjustments.

All quantities are based on completed stock move lines. The report date uses
the current user's timezone. Material usage is identified from stock moves
linked to a material usage line.

## Notes

- The report is movement-driven: it lists product/location/date combinations
  with movements during the selected period, rather than producing a row for
  every product and every day.
- Opening stock is calculated from movements before the selected start date.
  The daily balance currently adds that opening stock to that day's movement
  totals; it is not a running balance across multiple days in the selected
  period.
