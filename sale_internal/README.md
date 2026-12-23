Innovix Purchase Order Module Modification
==========================================
This module is created by DEV-PMK.

O## Description
The `sale_internal` module is an extension of the standard Odoo `sale` module. It introduces internal sales functionality by adding an internal reference field and a boolean flag to identify internal orders.

## Features
- Internal Reference field for sale orders
- Boolean field to mark orders as internal
- Onchange method to prefix the reference with 'INT-' for internal orders

## Installation
1. Copy the `sale_internal` module to your Odoo `addons` directory.
2. Update the Odoo module list.
3. Install the `Sale Internal` module from the Odoo Apps menu.

## Dependencies
- `sale`

## Usage
1. Create a new sale order.
2. Check the `Internal Order` checkbox.
3. The `Internal Reference` field will be automatically prefixed with `INT-`.

## License
LGPL-3