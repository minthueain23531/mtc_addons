# Edit Approved Sales Quotations

The **Edit Approved Sales Quotations** module adds controlled editing access for
approved sales quotations. It inherits `sale.order` and allows users in a
dedicated security group to unlock selected quotation fields before the quotation
is converted into a sales order.

## Features

- Adds the **Edit Approved Sales Quotations** security group.
- Gives authorized users access to the **Can Edit** control on approved quotations.
- Applies read-only protection to quotation headers and order lines.
- Prevents editing after the quotation becomes an order or is confirmed.
- Keeps the `can_edit` setting reset on record creation and updates.

## Access Control

Assign the **Edit Approved Sales Quotations** group to users who are allowed to
modify approved quotations. The group inherits the standard internal-user
group (`base.group_user`).

Users outside this group continue to see approved quotations as read-only
where the module's read-only conditions apply.

## Read-Only Behavior

The module adds read-only conditions for fields such as:

- Customer
- Branch
- Sales team
- Validity date
- Order date
- Pricelist
- Payment terms
- Order type and confirmation date
- Quotation template
- Employee and sales types
- Industry
- Order lines

An approved quotation remains protected when the authorized edit control is not
enabled or when `order_state` is `order`. Once the quotation leaves the editable
draft/sent states or is confirmed, the module also applies read-only protection.

## Installation

1. Place `edit_approved_sale_quotations` in the Odoo addons path.
2. Update the Apps list.
3. Install **Edit Approved Sales Quotations**.

## Configuration

1. Open **Settings** and enable Developer Mode.
2. Open **Users & Companies > Users**.
3. Select a user.
4. Add the **Edit Approved Sales Quotations** group.

## Usage

1. Create or open a sales quotation.
2. Approve the quotation through the configured sales approval workflow.
3. An authorized user enables the **Can Edit** control while the quotation is in
   draft or sent state.
4. Edit the permitted quotation fields and order lines.
5. Confirm or convert the quotation; it will become read-only according to the
   module's state rules.

## Dependencies

- `base`
- `sale`
- `sale_internal`
- `innovix_branch`
- `stock_reserve`
- `payment_approval_matrix`

## Technical Details

The module extends `sale.order` with:

- `group_edit_approved_quotation`: computed boolean indicating whether the
  current user belongs to the edit security group.
- `can_edit`: a non-copyable edit-control boolean reset to `False`
  during create and write operations.

The view inheritance in `views/sale_order_view.xml` adds the edit control and
extends read-only attributes for the sales order form.

## License

LGPL-3
