Innovix Order Tempo Module Modification
==========================================
This module is created by DEV-PMK.

## Overview
This module provides a way to temporarily store shipping data, separated into **Delivery** and **Receipt**, including customer/vendor information, addresses, linked Sale/Purchase orders, and product line details.

## Features
- Auto-generated unique name format (e.g., `WH24-Aug-001`)
- Separate records for **Delivery** and **Receipt**
- Fields included:
  - Customer/Vendor Name
  - Delivery/Receipt Address
  - Delivery/Receipt Date
  - Sale/Purchase Order No
  - Delivery/Receipts Name
  - Loading Location (Warehouse)
  - Product Line: Product Code, Description, UoM, Quantity

## Dependencies
- `sale`
- `purchase`
- `stock`

## Usage
1. Install the module.
2. Go to **Order Tempo** menu under Warehouse.
3. Create a new Delivery or Receipt record.
4. Add products in line items.
