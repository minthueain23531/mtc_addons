# Unrealized Currency Revaluation Custom Entries

This Odoo 18 Enterprise module extends the **Unrealized Currency Gains/Losses**
adjustment process. It keeps Odoo's standard adjustment entry and creates the
additional valuation, profit/loss, and reversal journal entries required by the
custom accounting flow.

## Dependencies

- Odoo 18 Enterprise
- `account_reports`

## Configuration

Open **Accounting > Configuration > Settings** and configure the accounts under
**Unrealized currency revaluation custom entries**:

- **Exchange Valuation Asset Account (BB)**: current asset account.
- **Exchange Valuation Liability Account (CC)**: current liability account.
- **Unrealized Exchange Loss Account (DD)**: expense account.
- **Unrealized Exchange Gain Account (EE)**: income account.

The selected adjustment journal must have a **Default Account (AA)**. The wizard
uses that journal default account for both the Income Account and Expense Account;
both fields are read-only in the wizard.

AA, BB, CC, DD, and EE must be five different accounts. The module blocks entry
creation and displays a configuration error if a required account is missing or
duplicated.

## Accounting Flow

When **Create Entry** is clicked, the module creates the following linked moves:

### FF - Odoo adjustment entry

Odoo's standard unrealized currency adjustment entry. The module does not replace
or recreate its journal lines. FF is stored as the source entry for all custom
entries.

### GG - Valuation transfer

- Every FF line whose account is not AA is copied with debit and credit reversed.
- Reversed lines with an asset account type are netted together. Their opposite
  balance is posted to BB.
- Reversed lines with a liability account type are netted together. Their
  opposite balance is posted to CC.
- GG therefore keeps the reversed original lines and adds one BB line and one CC
  line when both account-type groups have a non-zero balance.

### HH - Profit/loss transfer

The combined balance of the AA lines in FF is added to AA's posted opening
balance before the wizard date. Journal items dated on the wizard date are
excluded. The resulting balance determines the account and direction. Odoo
calculates a line balance as debit minus credit:

- Positive FF AA balance plus opening (loss): debit DD and credit AA.
- Negative FF AA balance plus opening (gain): debit AA and credit EE.
- Zero net balance: HH is not created.

### II - Custom reversal

II is dated with the wizard's **Reversal Date**:

- Reverse the BB and CC lines created in GG.
- Balance the difference with AA.
- Link the move to FF using both the custom source link and Odoo's
  `reversed_entry_id`.

## Entry Lifecycle

- Posting FF posts GG and HH.
- Resetting FF to draft resets GG and HH to draft.
- Cancelling FF cancels GG and HH.
- II follows the reversal entry lifecycle and is not synchronized with GG/HH.
- FF cannot be deleted while related custom entries exist because the source link
  uses a restrictive foreign key.
- A database constraint prevents duplicate GG, HH, or II entries for the same FF.

## Example: Mixed Gain and Loss

If the combined AA balance in FF is positive 1,000 and AA has no prior posted
opening balance, the result is a net loss of 1,000:

- GG reverses the original non-AA lines and balances them through BB and CC.
- HH debits DD by 1,000 and credits AA by 1,000.
- II reverses the GG BB/CC lines and balances the 1,000 difference through AA.

## Technical Notes

- Custom moves are linked through `unrealized_revaluation_source_move_id`.
- Entry types are stored in `unrealized_revaluation_entry_type`.
- Source and entry-type fields are indexed.
- All entry creation and posting occurs in the same database transaction, so an
  error rolls back the complete operation.
- The implementation uses batched Odoo recordsets and only processes the journal
  lines of the current adjustment entry.

## Testing

Automated tests cover:

- GG, HH, and II amounts and source links.
- Gain and loss selection logic.
- FF post, draft, and cancel synchronization with GG and HH.

Run the module tests on a test database with the following command:

    odoo-bin -c <config> -d <database> -u account_unrealized_revaluation_custom --test-enable --test-tags /account_unrealized_revaluation_custom --stop-after-init
