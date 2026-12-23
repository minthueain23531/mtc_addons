# Stock Valuation Reversal

Version 18.0.1.4.0

| Cost method | Supplier Return | Supplier Reversal | Customer Return | Customer Reversal |
| --- | --- | --- | --- | --- |
| Standard | Odoo default | Odoo default | Odoo default | Odoo default |
| AVCO | Current average (default) | Source receipt valuation | Current average | Source delivery valuation |
| FIFO | Odoo default | Odoo default | Odoo default | Odoo default |

Return and Reversal actions are both available on completed receipts/deliveries.
AVCO reversal of a reversal uses the immediately preceding source valuation.
Source valuation includes linked adjustments; it is not necessarily the PO price.
Standard/FIFO reversals do not guarantee historical cost.

Core files are unchanged. Extension hooks call super(); AVCO customer return
pricing is supplied before standard cost updates and accounting generation.
AVCO exact reversal correction is applied before journal creation, preserving
posted-entry audit trails. Payment Approval resume handling is retained.
The applied flag indicates the reversal workflow completed, including default
valuation for Standard/FIFO. Source-target audit amounts apply only to AVCO.

Upgrade this module and restart the Odoo service to load Python/view changes.
Run tests on a disposable database using --test-enable
--test-tags /stock_valuation_reversal --stop-after-init.
Negative stock, landed costs, lot valuation, and other custom costing overrides
require integration acceptance testing. Existing posted transfers are not migrated.

## Posted vendor bill guard (18.0.1.5.0)

GRN reversals are blocked when a same-company posted vendor bill links to the
source receipt Packing List. Draft/cancelled bills and vendor credits do not
block. Checks run at wizard opening, both reversal creation actions, reversal
validation and picking completion. Ordinary returns and customer returns are
unchanged. Multiple GRNs sharing that Packing List are all blocked.
