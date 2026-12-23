Innovix Purchase Order Module Modification
==========================================
This module is created by HSN.

Overview
--------
This module allow to customize modifications of purchase order module.

Features
--------
- Odoo base customizations related with purchase order
- Inquire

Installation
------------
1. Ensure your Odoo instance is running.
2. Place the module folder in your Odoo `addons` directory.
3. Update the module list:
   .. code-block:: bash

       ./odoo-bin -c your-config-file -u purchase_internal

4. Install the `Purchase Internal` module via the Odoo Apps menu.

Usage
-----
1. Navigate to **Purchase > Quotations**.

Technical Details
-----------------
  - **Inherit Models**:
    - `res.partner`: inherit res_partner model and add new partner fields for vendor form
  - **Models Added**:
    - `purchase.inquire`: create new model
  - **Views Modified**:
    - Purchase > Vendor
    - Purchase > Purchase Inquire

Code Documentation
------------------


Dependencies
------------
This module depends on the following Odoo modules:
- `base`
- `purchase`
- `stock`, 
- `stock_dropshipping`, 
- `purchase_stock`,
- `innvoix_master_data`,
- `product`,

Contributing
------------
We welcome contributions! To contribute:
1. Fork the repository.
2. Create a feature branch.
3. Submit a pull request with a detailed description of your changes.

License
-------
This module is released under the LGPL-3.0 License.

Maintainers
-----------
Developed and maintained by the **Innovix Solutions** Odoo Development Team.
