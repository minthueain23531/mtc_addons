# Account Report Internal

This custom Odoo 18 module extends the functionalities of **Account Receivable** and **Account Payable** by providing enhanced internal reporting tools and customizations.

## 🔍 Overview

The `account_report_internal` module is designed to build upon the core accounting features in Odoo, specifically targeting:
- Internal reporting for Accounts Receivable
- Internal reporting for Accounts Payable
- Custom views, filters, and report layouts
- Possible integration with additional internal analytics or KPIs

## 🚀 Features

- Custom reports for customer and vendor accounts
- Extended filtering and grouping options
- Enhanced reporting views for internal audits
- Integration points for external BI tools (if required)
- New models/fields to track internal metrics

## 🧱 Dependencies

This module depends on the following core Odoo modules:

- `account`
- `account_reports`

Ensure these are installed and configured before using this module.

## 📦 Installation

1. Clone or download the module into your Odoo 18 `addons` directory:
2. Restart your Odoo server.
3. Activate Developer Mode in Odoo.
4. Go to **Apps**, search for **Account Report Internal**, and install it.

## ⚙️ Configuration

No additional configuration is needed. Once installed, you will see new menu items under:
- Accounting > Reporting > Internal Receivable Reports
- Accounting > Reporting > Internal Payable Reports

## 🛠️ Usage

1. Navigate to the appropriate section under Accounting > Reporting.
2. Use the custom filters or groupings to analyze the data.
3. Export reports as PDF/XLS for internal auditing or review.

## 🧾 Security

- Includes basic access rules for the `account.group_account_manager` and `account.group_account_user`.
- Make sure to grant the appropriate rights to access the reports.


