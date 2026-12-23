Customer Complaint Report  
==========================================
Overview
--------
This module allow to print customer complain report view and excel.

Features
--------
- print customer complain report view
- print customer complain report excel

Installation
------------
1. Ensure your Odoo instance is running.
2. Place the module folder in your Odoo `addons` directory.
3. Update the module list:
   .. code-block:: bash

       ./odoo-bin -c your-config-file -u crm_customer_complain_report

4. Install the `Customer Complain Report ` module via the Odoo Apps menu.

Usage
-----
1. Navigate to **CRM > Reporting > Customer Complain Report .

Technical Details
-----------------
  - **Models Added**:

    - `main`,`customer_complain`,`customer_complain_report`,
  - **Views Modified**:

    - CRM > Reporting > Customer Complain Report ,

    

Code Documentation
------------------


Dependencies
------------
This module depends on the following Odoo modules:
- `crm_customer_complaint_resolution`, 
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
