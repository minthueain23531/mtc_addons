# Innovix UoM Internal Update Module
This module is created and maintained by **Innovix**.

## Overview
The **UoM Internal Update** module provides updates and modifications to **Units of Measure (UoM)** and **UoM Categories** in **Odoo 18**.  
It ensures that product measurements, conversions, and categories are standardized across Sales, Purchases, Inventory, and Manufacturing operations.

## Features
- Add or update **UoM Categories** (e.g., Weight, Length, Volume, Time).
- Add new **Units of Measure** or modify existing ones.
- Define and update **conversion ratios** within UoM categories.
- Ensure a consistent **internal reference UoM** across operations.
- Improve accuracy for product movements, reporting, and valuation.

## Dependencies
- `stock`
- `uom`

## Installation
1. Place the module in your Odoo `addons` directory.
2. Update the app list:
   ```bash
   ./odoo-bin -u innovix_uom_internal -d your_database
