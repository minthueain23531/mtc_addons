Innovix Inventory Product Menu Modification
============================================
This module is created by NWM.

Overview
--------
This module allow to create new models and menus.

Features
--------
- create new menus
- create new models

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
1. Navigate to **Inventory > Configuration > Product**.

Technical Details
-----------------
  - **Models Added**:
    - `product.group`,`product.color`,`product.grade`,`product.size`,
    - `product.thick`,`product.width`,`product.density`,`product.class`,
  - **Views Modified**:
    - Inventory > Products > Product Group,
    - Inventory > Products > Color,
    - Inventory > Products > Grade,
    - Inventory > Products > Size,
    - Inventory > Products > Think,
    - Inventory > Products > Width,
    - Inventory > Products > Density,
    - Inventory > Products > Product Class

Code Documentation
------------------


Dependencies
------------
This module depends on the following Odoo modules:
- `base`, 
- `sale`, 
- `product`,
- `analytic`,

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
