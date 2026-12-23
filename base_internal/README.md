Innovix NRC Menu Modification
==========================================

Overview
--------
This module allow to customize modifications of base model.

Features
--------
- add new fields of partner model
- change labels of exiting fields of partner model
- classify customer rank,supplier rank of partner model

Installation
------------
1. Ensure your Odoo instance is running.
2. Place the module folder in your Odoo `addons` directory.
3. Update the module list:
   .. code-block:: bash

       ./odoo-bin -c your-config-file -u base_internal

4. Install the `Base Internal` module via the Odoo Apps menu.

Usage
-----
1. Navigate to **Sales > Orders > Customers**.

Technical Details
-----------------
  - **Inherit Models**:
    - `res.partner`: inherit res_partner model and add new customer fields for customer form
  - **Views Modified**:
    - Sales > Orders > Customers

Code Documentation
------------------


Dependencies
------------
This module depends on the following Odoo modules:
- `base`, 
- `account`, 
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
