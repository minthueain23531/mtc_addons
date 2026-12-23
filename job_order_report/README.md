Job Order Report
==========================================
Overview
--------
This module allow to print job order report view and excel.

Features
--------
- print job order report view
- print job order report excel

Installation
------------
1. Ensure your Odoo instance is running.
2. Place the module folder in your Odoo `addons` directory.
3. Update the module list:
   .. code-block:: bash

       ./odoo-bin -c your-config-file -u job_order_report

4. Install the `Job Order Report ` module via the Odoo Apps menu.

Usage
-----
1. Navigate to **Manufacturing > Reporting > Job Order Report .

Technical Details
-----------------
  - **Models Added**:

    - `main`,`job_order`,`job_order_report`,
  - **Views Modified**:

    - Manufacturing > Reporting > Job Order Report ,

    

Code Documentation
------------------


Dependencies
------------
This module depends on the following Odoo modules:
- `mrp`, 
- `base`,
- `web`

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
