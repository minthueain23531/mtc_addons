ISO Number Footer Module
==========================================
This module is created by DEV-PMK.

## Overview
This module allows you to define **ISO Numbers** per model (e.g., Sale Order, Purchase Order).  
When printing a **Sale Order report**, the footer automatically shows the ISO number if configured.

## Features
- New model `iso.document` to manage ISO Numbers.
- Link ISO Number with any Odoo model (`ir.model`).
- Footer in Sale Order report displays ISO Number.

## Installation
1. Copy the module folder `iso_number_footer` into your Odoo addons path.
2. Update app list and install **ISO Number Footer**.
3. Navigate to **ISO Number → ISO Documents** and configure ISO numbers.

## Usage
- Go to **ISO Number → ISO Documents**
- Create a record:
  - Select **Sale Order (sale.order)** as Model.
  - Enter ISO Number.
- Print Sale Order → footer shows ISO Number.

## Compatibility
- Odoo Version: **18.0**