Innovix Inventory Product Menu Modification
============================================
This module is created by MTE.

Overview
--------
This module allow to make Landed Cost in PO & Bill.

Features
--------
- To Prepare Landed Cost in PO
- To Generate Invoice Line in Bill

Installation
------------
1. Ensure your Odoo instance is running.
2. Place the module folder in your Odoo `addons` directory.
3. Update the module list:
   .. code-block:: bash

       ./odoo-bin -c your-config-file -u po_landed_cost

4. Install the `PO Landed Cost` module via the Odoo Apps menu.

Usage
-----
1. Navigate to **Request For Quotation or Purchase Order Form > Landed Cost [New Tab]**.

Technical Details
-----------------
  - **Models Added**:
    - `po.landed.cost`

Code Documentation
------------------


Dependencies
------------
This module depends on the following Odoo modules:
- `purchase`, 
- `stock_landed_costs`, 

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
