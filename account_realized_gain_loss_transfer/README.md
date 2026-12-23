Account Reconcile Gain | Loss Transfer
==========================================
This module is created by DEV.minthu.

Overview
--------
This module allow to transfer From account to account base on Balance
for eg:
if balance > 0: From (CR) To (DR)
if balance < 0: From (DR) To (CR)
if balance = 0: Show MSG 'Nothing Left to Generate.'

Features
--------
- To Prepare Transfer Data
- Apply Transfer (Account.Move)

Installation
------------
1. Ensure your Odoo instance is running.
2. Place the module folder in your Odoo `addons` directory.
3. Update the module list:
   .. code-block:: bash

       ./odoo-bin -c your-config-file -u account_realized_gain_loss_transfer

4. Install the `Realized Gain Loss Transfer` module via the Odoo Apps menu.

Usage
-----
1. Wizard View Only**.

Technical Details
-----------------
  - **Models Added**:
    - `realized.account.transfer`,

Code Documentation
------------------


Dependencies
------------
This module depends on the following Odoo modules:
- `account`, 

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
