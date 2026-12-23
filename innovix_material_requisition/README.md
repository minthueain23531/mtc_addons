Innovix Inventory Product Menu Modification
============================================
This module is created by MTE.

Overview
--------
This module allow to register Material Requisition.

Features
--------
- to create material requisition
- to create issue or internal transfer 
- to register with PR Request
- Approval Process [Approver1 > Approver2 > Approver3 > Issued or PR Request > Manual CLose]

Installation
------------
1. Ensure your Odoo instance is running.
2. Place the module folder in your Odoo `addons` directory.
3. Update the module list:
   .. code-block:: bash

       ./odoo-bin -c your-config-file -u innvoix_master_data

4. Install the `Innvoix Master Form` module via the Odoo Apps menu.

Usage
-----
1. Navigate to **Material Requisition > Operation**.

Technical Details
-----------------
  - **Models Added**:
    - `material.requisition`,`material.requisition.items`,
  - **Views Modified**:
    - Material Requisition > Operation > Material Requisition,

Code Documentation
------------------


Dependencies
------------
This module depends on the following Odoo modules:
- `base`, 
- `sale`, 
- `product`,
- `hr`,
- `innvoix_master_data`,
- `product_internal`,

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
