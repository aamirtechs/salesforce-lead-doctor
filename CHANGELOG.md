# Changelog

## Unreleased

* Add `--diff OLD.csv` to compare lead exports in text and JSON reports.

## 1.0.0 - 2026-12-18

Initial release.

* Offline audit of one Salesforce Leads CSV export, one lead
  per row. A file needs at least one of Id, Email, LastName
  or Company to count as a Leads export; anything else is
  rejected with exit 2. Header matching is case-insensitive
  and ignores spaces and underscores, so the Salesforce API
  names (FirstName, HasOptedOutOfEmail, NumberOfEmployees),
  the report labels (First Name, Email Opt Out, Employees)
  and snake_case all work. Absent optional columns switch
  their checks off. Checkbox fields accept true/false,
  yes/no and 1/0; anything else warns as unknown rather
  than being guessed.
* Staleness is judged as of the newest date in the file by
  default, printed in every report, with `--as-of` to
  override, so the same export always audits the same way.
* Errors: missing LastName or Company (the Salesforce
  required fields), invalid email syntax, duplicate email
  after case folding, duplicate Salesforce Id, converted
  lead still in an open status, Closed - Converted status
  without IsConverted, converted lead with no
  ConvertedDate, ConvertedDate on a lead not marked
  converted, ConvertedDate before CreatedDate, lead with
  no email, phone or mobile, rows with more cells than the
  header.
* Warnings: obvious domain typos from a small built-in list
  (gmial.com, gmail.con, hotmial.com and similar, with the
  likely correction), same inbox after plus-tag stripping,
  duplicate leads by phone or mobile and by name plus
  company, missing first name, placeholder last name and
  company, missing email or phone when the other channel
  exists, invalid phone and mobile shape with
  international formats accepted, missing or unknown
  status (Salesforce defaults and common custom values
  accepted), unknown rating, Hot rating on a rejected lead,
  Hot rating on a stale or never-contacted lead, opted-out
  or do-not-call lead still in an open status, unreadable
  checkbox values, missing owner, missing lead source,
  never-contacted New leads (no activity ever, at least
  `--new-lead-days` old, default 7), stale open leads (no
  activity for at least `--stale-days`, default 90), role
  addresses with their share of the export, disposable
  domains from a small built-in list, free-mail address on
  a company lead with the free-mail share in the summary,
  invalid website, website and email domain mismatch,
  invalid, negative or zero AnnualRevenue, invalid or zero
  NumberOfEmployees, invalid US ZIP code, Id that is not a
  Salesforce Lead Id, bulk import smell (same-minute
  CreatedDate block), missing, invalid, future or
  out-of-order dates including activity after conversion.
* Thresholds are inclusive: exactly 90 days stale and a New
  lead exactly 7 days old with no activity both count. A
  New lead inside the new-lead window is too new to judge
  and is never flagged. Opted-out and do-not-call leads
  skip the silence checks. A converted lead is never a
  cleanup candidate, however stale the record.
* Report: leads, health score (100 minus (100 times errors
  plus 20 times warnings) divided by leads, floored at 0),
  as-of date and source, open, converted and closed counts,
  with-email, mailable open, callable open, opted-out and
  do-not-call counts, never-contacted, stale and duplicate
  counts, role and free-mail shares, disposable count,
  company, owner, phone and lead source coverage, cleanup
  candidates and estimated mailable after cleaning,
  by-status, by-rating, by-source and top-domains
  breakdowns, top five fix codes, findings grouped by code
  with row, lead, message and fix hint.
* Flags: `--format text|json|csv`, `--json`, `--check`,
  `--strict`, `--fail-on error|warning|never`,
  `--stale-days`, `--new-lead-days`, `--bulk-threshold`,
  `--as-of`, `--cleanup-out` with `--suppress-out` as an
  alias (writes cleanup candidates for human review, sends
  nothing, converted leads never included), `--verbose`,
  `--max-examples`, `--out`. Exit codes 0 clean at the fail
  level, 1 findings at or above it, 2 file or usage error.
* Samples: `samples/clean.csv` (8 leads, health 100, exit
  0), `samples/warnings-only.csv` (8 leads, 0 errors, 10
  warnings, health 75, exit 0 by default and 1 with
  `--strict`), `samples/sample.csv` (28 leads, 9 errors,
  29 warnings, health 48, exit 1, 8 cleanup candidates,
  estimated mailable falling to 12 after cleaning).
* Judgment calls: converted leads are never cleanup
  candidates; duplicates are reported three ways (exact
  email is an error, plus-tag, phone and name-plus-company
  are warnings because each can be deliberate); free-mail
  is flagged when a company is attached, which on
  Salesforce leads is nearly always; unknown status and
  rating values warn rather than error because Salesforce
  picklists are customisable; checkbox values are never
  guessed; typo, disposable and free-mail lists are small
  and built in so nothing leaves the machine.
* Zero dependencies, Python 3.9 or newer. 156 tests.
