{
    'name': 'Master Data',
    'version': '18.0.1.0.0',
    'category': 'Technical',
    'summary': 'Core Master Data Models - Sales Types and Base Configurations',
    'description': """

          Master Data Module
          ==================
          This module provides core master data models that can be used across 
          multiple modules without creating circular dependencies.

          Features:
          ---------
          * Sales Types - Define and manage different sales categories
          * Centralized master data management
          * Reusable across all modules
          * No dependencies on other business modules

          Purpose:
          --------
          This module acts as a base for master data to avoid cross-dependencies
          between modules. Other modules can depend on this module to access
          shared master data without circular dependency issues.

          Models Included:
          ----------------
          * sales.types - Sales type classifications
      """,
    'author': 'Innovix Solutions',
    'website': 'https://www.innovix-solutions.com',
    'depends': ['base','sale', 'accountant'],
    'data': [
        'security/ir.model.access.csv',
        'views/sales_types/sales_types_view.xml',
    ],
    'installable': True,
    'application': True,
    'auto_install': False,
    'license': 'LGPL-3',
    'sequence': 1,
}