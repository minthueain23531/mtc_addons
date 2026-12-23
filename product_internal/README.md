Innovix Inventory Product Menu Modification
============================================
This module is created by NWM.

Overview
--------
This module allow to customize modifications of product menu.

Features
--------
- add new fields of product model
- change labels of exiting fields of product model
- modify product form/tree views

Installation
------------
1. Ensure your Odoo instance is running.
2. Place the module folder in your Odoo `addons` directory.
3. Update the module list:
   .. code-block:: bash

       ./odoo-bin -c your-config-file -u product_internal

4. Install the `Product Internal` module via the Odoo Apps menu.

Usage
-----
1. Navigate to **Inventory > Products > Products**.

Technical Details
-----------------
  - **Inherit Models**:
    - `product.template`: inherit product_template model and add new product fields for product form
  - **Views Modified**:
    - Inventory > Products > Products

Code Documentation
------------------


Dependencies
------------
This module depends on the following Odoo modules:
- `base`, 
- `product`, 
- `innvoix_master_data`,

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
