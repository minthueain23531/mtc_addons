Innovix Inventory Product Menu Modification
==========================================
This module is created by DEV.minthu.

Overview
--------
This module allow to register Material Requisition.

Features
--------
- To Create Contra Reconciliation
- Contra Account & Journal Setting 
- Reconcile Contra in payment
- Check Contra in Invoice & Bill

Installation
------------
1. Ensure your Odoo instance is running.
2. Place the module folder in your Odoo `addons` directory.
3. Update the module list:
   .. code-block:: bash

       ./odoo-bin -c your-config-file -u account_reconcile_contra

4. Install the `Account Reconcile Contra` module via the Odoo Apps menu.

Usage
-----
1. Wizard View Only**.

Technical Details
-----------------
  - **Models Added**:
    - `contra.check`,

Code Documentation
------------------


Dependencies
------------
This module depends on the following Odoo modules:
- `account_followup`, 
- `account`, 
- `base`,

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
