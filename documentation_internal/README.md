 Document Detail Modification
==========================================

Overview
--------
This module allow to customize modifications of documents module and to add new form in documents module.

Features
--------
- add new form in document module
- add new template on document form

Installation
------------
1. Ensure your Odoo instance is running.
2. Place the module folder in your Odoo `addons` directory.
3. Update the module list:
   .. code-block:: bash

       ./odoo-bin -c your-config-file -u documentation_internal

4. Install the `Documentation Internal` module via the Odoo Apps menu.

Usage
-----
1. Navigate to **Documents > Configuration > Shipping Document.

Technical Details
-----------------
  - **Inherit Models**:
    
  - **Views Modified**:
    - Documents > Configuration > Shipping Document

Code Documentation
------------------


Dependencies
------------
This module depends on the following Odoo modules:
- `documents`, 
- `mail`,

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
