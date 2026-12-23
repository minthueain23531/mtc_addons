Innovix NRC Menu Modification
==========================================

Overview
--------
Branch is an organizational unit inside a company, mainly used to segregate operations (like sales, purchases, stock, and accounting) without creating separate legal companies.

Features
--------
- Add branch_id field in key business models (Sale Order, Purchase Order, Invoice, Stock Picking, Payment, Expense, etc.).
- Allow assigning users to one or multiple branches (user access rights).
- Segregate records by branch (sales, purchases, accounting entries, inventory operations).
- Support reporting by branch (sales report, stock report, financial report with branch breakdown).
- Optionally link warehouses, journals, analytic accounts to branches.
- Enable branch switching (like company switching) for users with multi-branch access.

Installation
------------
1. Ensure your Odoo instance is running.
2. Place the module folder in your Odoo `addons` directory.
3. Update the module list:
   .. code-block:: bash

       ./odoo-bin -c your-config-file -u innovix_branch

4. Install the `Innovix Branch` module via the Odoo Apps menu.

Usage
-----
1. Navigate to **Accounting > Accounting > Branch**.

Technical Details
-----------------
  - **Inherit Models**:
    
  - **Views Modified**:
    - Accounting > Accounting > Branch

Code Documentation
------------------


Dependencies
------------
This module depends on the following Odoo modules:
- `base`, 
- `account`, 
- `sale`,
- `purchase`,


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
