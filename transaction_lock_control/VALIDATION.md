# Missing-date write correction — 2026-11-17

- Version: 18.0.1.2.1.
- Only the pre-write check can use a supplied target date when the original
  target date is empty. A nonempty original target is still checked first.
- Post-write checks still inspect actual values inside the existing savepoint;
  action, create, delete and detail checks retain their original behavior.
- Pending Datetime values use the rule timezone, like persisted Datetimes.
- Six new regression methods cover missing Date/Datetime completion, inclusive
  lock and timezone boundaries, missing/cleared values, mixed locked batches,
  and independent rules targeting other date fields.
- Packing List scenario verified in isolated project clone dep_loop_verify_20261115:
  blank -> 18 November 2026 08:00 Yangon accepted; closed/cleared dates blocked.
  This used a disposable Packing List because PL001137 is absent from the older
  snapshot. All scenario changes rolled back; live records were untouched.
- Fresh regression database: tlc_missing_date_verify_20261117. Test evidence in
  Office/tlc_missing_date_fix_20261117/tests.log and packing_console.log.
- Full Odoo regression suite: 30 tests passed, 0 failures, 0 errors. Includes
  existing locked-date escape, hard lock, exceptions, actions, company/domain
  changes, detail CRUD, automation integration, and the six new regressions.
- Server restart is required to load the Python change. Upgrade
  transaction_lock_control to register version 18.0.1.2.1.

# Previous validation — 2026-11-03

- Runtime: existing D:/Odoo/v18/.venv (Python 3.12.10).
- Odoo source: D:/Odoo/v18/odoo18e_standard_july14.
- Isolated PostgreSQL database: tlc_verify_20261103.
- Final run: **22 test methods, 0 failures, 0 errors**.
- base_automation was installed and its registry-refresh interaction was tested.
- XML views/security files loaded successfully through an Odoo module update.
- Python and XML syntax checks passed.
- Performance update: final rerun in tlc-performance-final-tests.log passed all
  22 test methods (0 failures/errors). See PERFORMANCE.md for benchmark scope.
- Original v18e_mtc_03 database was only queried for installed modules/model names;
  no module installation, company locks or business records were changed there.
- Final test log: Office/tlc-test-3.log. Earlier logs include failures fixed before
  the successful final run (reserved field naming, test action/date semantics and
  an absent stock fixture).

## Still required for project rollout

2026-11-04 checkbox correction: added Purchase regression covering closed-period
create, date/vendor-reference/detail edits with Create/Edit restrictions off,
Confirm/Delete restrictions on, and re-enabling CRUD restrictions. Earlier test
fixture required an explicit product_qty for a purchase note line on this build.

Install on a project staging database and configure the intended company/model/
date/action/detail mappings. No active rules are shipped. Project-specific
Packing List, subcontracting and stock backdate workflows need scenario-based UAT
with agreed mappings. Generic tests are not a claim that all custom workflows have
already been accepted. UI buttons are not hidden; server-side restrictions apply
when actions or saves are attempted.
