# Maintenance Internal Module for Odoo 18

This module extends the standard maintenance module to handle internal maintenance requests with approval workflows.

## Features

- Internal maintenance request flagging
- Department association for requests
- Priority levels for internal requests
- Approval workflow with status tracking
- Custom views for managing internal requests
- Security groups for approvers and users

## Installation

1. Place the module in your Odoo addons directory
2. Install the module through the Odoo Apps interface or command line
3. Configure user groups as needed

## Configuration

1. Go to Settings > Users & Companies > Groups
2. Assign users to "Maintenance Internal Manager" group for approval permissions
3. Assign regular users to "Maintenance Internal User" group for submission rights

## Usage

1. Create a new maintenance request
2. Check "Internal Request" to enable internal workflow
3. Fill in department and priority information
4. Submit for approval
5. Approvers will see the request in their dashboard and can approve/reject

## Dependencies

- Odoo Maintenance module

## License

LGPL-3