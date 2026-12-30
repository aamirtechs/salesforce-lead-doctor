# salesforce-lead-doctor

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://github.com/aamirtechs/salesforce-lead-doctor/blob/main/LICENSE) [![PRs Welcome](https://img.shields.io/badge/PRs-welcome-brightgreen.svg)](https://github.com/aamirtechs/salesforce-lead-doctor/issues)

A zero-dependency Python CLI that audits a Salesforce Leads
CSV export offline. Salesforce will happily store a lead with
a typo domain, no owner, no company, a converted lead still
sitting in Working - Contacted, an opted-out lead in a call
list, and a Hot lead nobody has touched since August, and
nobody notices until a rep works the wrong list view, a
conversion report disagrees with the pipeline, or somebody
calls a person who asked not to be called. Paid enrichment
and verification services check mailboxes online. This tool
does the offline half they skip: duplicates, ownership,
conversion hygiene, consent leakage and staleness, before
the next cadence, import or list pull.

It runs on your own machine, in CI, or inside an agency
script, with no account, no API key and no network.
No lead data leaves the machine, which matters when the
file is your whole pipeline.

## Install

Requires Python 3.9 or newer. No dependencies beyond the
standard library.

```bash
pip install salesforce-lead-doctor
```

Or run it straight from the source checkout:

```bash
python3 salesforce_lead_doctor.py samples/sample.csv
```

## Input

One lead per row. A file counts as a Salesforce Leads export
when it has at least one of `Id`, `Email`, `LastName` or
`Company`; anything else is rejected with exit 2 instead of
being audited as if every lead were blank. Optional columns
the checks use when present: `FirstName`, `LastName`,
`Company`, `Email`, `Phone`, `MobilePhone`, `Status`,
`LeadSource`, `Rating`, `Industry`, `AnnualRevenue`,
`NumberOfEmployees`, `IsConverted`, `ConvertedDate`,
`CreatedDate`, `LastActivityDate`, `LastModifiedDate`,
`OwnerId` (or an owner name), `Title`, `Website`, `City`,
`State`, `Country`, `PostalCode`, `DoNotCall`,
`HasOptedOutOfEmail` and `Description`.

Header matching is case-insensitive and ignores spaces and
underscores, so the Salesforce API names (`FirstName`,
`HasOptedOutOfEmail`, `NumberOfEmployees`), the report labels
(`First Name`, `Email Opt Out`, `Employees`) and snake_case
all work. An optional column that is absent entirely switches
its checks off instead of flagging every row. Checkbox fields
accept true/false, TRUE/FALSE, yes/no and 1/0; anything else
warns as unknown rather than being guessed, because guessing
wrong on `HasOptedOutOfEmail` is a compliance problem.

Staleness is judged as of the newest date in the file by
default, so the same export always audits the same way.
`--as-of YYYY-MM-DD` overrides it, and the report always
prints which date and source it used.

## Usage

```bash
# Audit a leads export (exit 1 if any error is found)
python3 salesforce_lead_doctor.py leads-export.csv

# CI gate: fail on warnings too
python3 salesforce_lead_doctor.py export.csv --strict

# A 30 day stale window instead of the default 90
python3 salesforce_lead_doctor.py export.csv --stale-days 30

# New leads get 3 days before never-contacted counts
python3 salesforce_lead_doctor.py export.csv --new-lead-days 3

# Write cleanup candidates for human review (sends nothing)
python3 salesforce_lead_doctor.py export.csv --cleanup-out cleanup.csv

# Machine-readable findings for a fixing spreadsheet
python3 salesforce_lead_doctor.py export.csv --format csv --out findings.csv
python3 salesforce_lead_doctor.py export.csv --json
```

### Compare two exports

```bash
python3 salesforce_lead_doctor.py current.csv --diff previous.csv
python3 salesforce_lead_doctor.py current.csv --diff previous.csv --json
```

The current file is still audited normally. Text reports include added,
removed and changed leads. JSON includes a `diff` object with `added`,
`removed` and `changed` lists. Changed entries contain the lead identifier
and old/new values for owner, status, rating and conversion flag when
those columns exist in both files. Exit status continues to reflect audit
findings. CSV reports do not support `--diff`.

Matching uses the Salesforce Id first. If an Id is missing, matching uses
the trimmed, case-insensitive email address. Different nonempty IDs are
never merged by email. Duplicate IDs, ambiguous fallback matches and rows
with neither an Id nor an email produce an error with exit code 2.

| Flag | Default | Meaning |
| --- | --- | --- |
| `csv_file` | required | Salesforce Leads CSV path |
| `--format text\|json\|csv` | `text` | Report format; csv is one finding per row |
| `--json` | off | Shortcut for `--format json` |
| `--check` | off | CI gate: exit 1 when any error is found |
| `--strict` | off | Exit 1 on warnings as well as errors |
| `--fail-on error\|warning\|never` | `error` | Fail level; `--strict` and `--check` override it |
| `--stale-days DAYS` | `90` | Days with no activity before an open lead is stale; exactly this many counts |
| `--new-lead-days DAYS` | `7` | Days a New lead can sit with no activity before it counts as never contacted; exactly this many counts |
| `--bulk-threshold N` | `10` | Leads created in the same minute needed to flag a bulk import smell, when they are also at least 20 percent of the export |
| `--as-of YYYY-MM-DD` | newest date in file | Judge staleness as of this date |
| `--cleanup-out FILE` | none | Write cleanup candidates (email, lead, row, reasons) to this CSV; nothing is sent anywhere and converted leads are never included. `--suppress-out` is accepted as an alias |
| `--verbose` | off | Show every finding, not just examples |
| `--max-examples N` | `3` | Example findings per check code in text mode |
| `--out FILE` | stdout | Write the report to a file |

Exit codes: 0 clean at the fail level, 1 findings at or
above the fail level, 2 file or usage error (missing file,
or no Id, Email, LastName or Company column, so the file is
not a Salesforce Leads export).

## Example

Real output from the bundled messy sample
(`samples/sample.csv`, 28 leads), summary section:

```text
salesforce-lead-doctor 1.0.0
Leads: 28
Health score: 48/100
Errors: 9  Warnings: 29
As of: 2026-12-17 (newest date in file)  Stale window: 90 days  New-lead window: 7 days

Open: 22  Converted: 4  Closed: 5
With email: 26  Mailable open: 18  Callable open: 19  Opted out: 1  Do not call: 1
Never-contacted New: 1  Stale open: 1  Duplicate findings: 3
Role addresses: 1 (3.6 percent)  Disposable domains: 1  Free-mail addresses: 1 (3.6 percent)
With company: 27  With owner: 27  With phone: 26  With lead source: 27

Cleanup candidates: 8
Estimated mailable after cleaning: 12 (29.4 percent lower)
Converted leads are never cleanup candidates, however stale the record.

By status:
  Working - Contacted: 18
  Closed - Converted: 3
  Qualified: 2
  New: 2
  Closed - Not Converted: 1
  Partner: 1
  Unqualified: 1

By rating:
  Warm: 19
  Hot: 7
  Cold: 1
  Blazing: 1

By lead source:
  Web: 25
  Referral: 1
  Paid Search: 1
  (blank): 1

Top domains:
  (none): 3
  acme.example.com: 2
  gamma.example.com: 2
  delta.example.com: 2
  gmial.com: 1

Top fixes:
  invalid_email x1
  domain_typo x1
  duplicate_email x1
  duplicate_plus_tag x1
  email_opt_out_open x1
```

Every finding then prints with its row, the lead, what is
wrong, and a fix hint. The sample exits 1. Its 8 cleanup
candidates are the invalid address, the gmial.com typo, the
exact duplicate, the opted-out and do-not-call lead, the
never-contacted Hot New lead, the stale lead, the disposable
domain and the unreachable lead with no email or phone. The
converted lead still in Working - Contacted is an error to
fix in place, not a cleanup candidate, and converted leads
are never put on the cleanup list however stale the record
looks.

The other bundled samples:

* `samples/clean.csv`: 8 leads, 0 errors, 0 warnings,
  health 100/100, exit 0. It covers a converted lead, a
  closed not converted lead, Hot, Warm and Cold ratings,
  New, Working - Contacted, Nurturing and Qualified
  statuses, and international phone numbers, all with
  owner, company, source and recent activity.
* `samples/warnings-only.csv`: 8 leads, 0 errors,
  10 warnings (a missing phone, a gmail.con typo, a role
  address with no first name, a disposable domain, a stale
  lead, a never-contacted New lead, a free-mail address on
  a company lead, and a lead with no owner or lead source),
  health 75/100, exit 0 by default and exit 1 with
  `--strict`.

## What it checks

Errors:

* `missing_last_name`, `missing_company`: the two fields
  Salesforce requires on a lead, blank. A lead missing
  either cannot be saved or converted cleanly.
* `invalid_email`: address syntax that cannot be a real
  mailbox (missing or doubled @, spaces, consecutive dots,
  implausible top level domain). Syntax only; this tool
  never claims a mailbox exists.
* `duplicate_email`: the same address again after case
  folding, so `CAROL@gamma.example.com` and
  `carol@gamma.example.com` are one person counted twice.
* `duplicate_lead_id`: the same Salesforce Id on two rows,
  the sign of a doubled export inflating every count.
* `converted_open_status`: `IsConverted` is true but the
  status is still open, so the lead gets worked like a
  fresh prospect and counted in open pipeline.
* `closed_converted_not_flagged`: status Closed - Converted
  but `IsConverted` is not true, so conversion reports
  cannot see the conversion.
* `converted_no_date`: converted, by flag or by status,
  with a blank `ConvertedDate`, so conversion timing
  reports cannot place the lead.
* `converted_date_not_converted`: a `ConvertedDate` on a
  lead that is not marked converted, so one side of the
  record is stale.
* `converted_before_created`: `ConvertedDate` before
  `CreatedDate`, which breaks conversion cycle reporting.
* `unreachable_lead`: no email, no phone and no mobile.
  Nobody can contact this lead; it only inflates pipeline.
* `bad_row`: more cells than the header, the sign of an
  unquoted comma shifting the columns.

Warnings:

* `domain_typo`: an obvious typo of a common domain from
  a small built-in list, for example gmial.com, gmail.con
  and hotmial.com, with the likely correction named.
* `duplicate_plus_tag`: the same inbox once the plus tag
  is removed (`dave+shop@` and `dave@`). Reported as a
  warning, not an error, because plus addressing can be
  deliberate.
* `duplicate_phone`: the same number on another record
  under a different email, checking Phone and MobilePhone
  against each other, with formatting and a US country
  code normalised away before comparing.
* `probable_duplicate`: the same name at the same company
  under a different email.
* `missing_first_name`, `placeholder_last_name`,
  `placeholder_company`: no first name for personalisation
  and matching, or filler like Test or Unknown leaking
  into emails and account reports.
* `missing_email`, `missing_phone`: one contact channel
  missing while the other exists, so the lead is phone-only
  or email-only. Both missing is the unreachable error
  instead, never three findings for one gap.
* `invalid_phone`, `invalid_mobile`: letters, fewer than
  7 digits, or more than the 15 digit E.164 limit.
  International formats with a leading +, spaces, dashes
  and brackets pass.
* `missing_status`, `unknown_status`: no status, so the
  lead falls out of list views, or a status outside the
  Salesforce defaults (New, Working - Contacted, Nurturing,
  Closed - Converted, Closed - Not Converted) and the
  common custom values. The picklist is customisable, so
  this is a warning to check, not an error.
* `unknown_rating`: a rating that is not Hot, Warm or Cold.
* `hot_rejected_lead`: Rating Hot on an Unqualified, Junk,
  Dead or Closed - Not Converted lead. One field is stale.
* `hot_lead_stale`: Rating Hot on a lead that is stale or
  never contacted, the most expensive rot in the org.
* `email_opt_out_open`, `do_not_call_open`:
  `HasOptedOutOfEmail` or `DoNotCall` is true but the lead
  is still in an open status, one list pull away from being
  worked. The record can be valid; working it is not.
* `unknown_boolean_value`: a checkbox field that is not
  true or false, read as unknown rather than guessed.
* `missing_owner`: nobody owns the follow-up, so the lead
  falls out of every rep list view.
* `missing_lead_source`: source reporting cannot credit
  the channel that produced the lead.
* `never_contacted_new`: status New, no activity ever, at
  least `--new-lead-days` old (default 7). A New lead
  inside that window is too new to judge and is never
  flagged.
* `stale_open_lead`: an open lead with no activity for at
  least `--stale-days` (default 90, exactly 90 counts),
  including open leads with no activity ever once they are
  that old. Closed and converted leads are history, not
  rot, and opted-out or do-not-call leads skip the silence
  checks; they already carry the consent finding.
* `role_address`: info, sales, support and similar local
  parts, with their share of the export in the summary.
  Shared inboxes rarely reply to a sequence.
* `disposable_domain`: a well known throwaway mailbox
  service from a small built-in list.
* `free_mail_company_lead`: a gmail.com style address on a
  lead that also has a company, which breaks domain-based
  account matching. The summary also prints the free-mail
  share of the export, the number that tells a B2B team
  whether the list is really B2B.
* `invalid_website`, `website_email_mismatch`: a Website
  value with no plausible domain, or an email domain that
  matches neither the website domain nor a subdomain of
  it, which usually means a job change or a wrong company
  association. Free-mail, disposable and typo domains are
  skipped here; they already carry their own finding.
* `invalid_annual_revenue`, `negative_annual_revenue`,
  `zero_annual_revenue`, `invalid_employee_count`,
  `zero_employee_count`: firmographics that segmentation
  and territory rules will skip or misread. Currency
  symbols, thousands separators and k or m suffixes parse
  fine. Zero usually means unknown typed as a number.
* `invalid_postal_code`: a US lead whose PostalCode is not
  a 5 or 9 digit ZIP. Other countries are not judged.
* `invalid_lead_id`: an Id that is not 15 or 18 characters
  starting with the Lead prefix 00Q, so the row may be a
  contact, an account, or a spreadsheet invention.
* `bulk_import_smell`: at least `--bulk-threshold` leads
  (default 10) created in the same minute, or the same day
  for date-only exports, and at least 20 percent of the
  export, the shape of a purchased or migrated list. One
  finding per block, with the dominant lead source named.
* `missing_created_date`, `invalid_date`, `future_date`,
  `activity_before_created`, `modified_before_created`,
  `activity_after_conversion`: dates that stop staleness
  and conversion timing being judged, or that hide a stale
  lead.

The summary also prints open, converted and closed counts,
with-email, mailable open, callable open, opted-out and
do-not-call counts, never-contacted, stale and duplicate
counts, role and free-mail shares, disposable count,
company, owner, phone and lead source coverage, by-status,
by-rating, by-source and top-domains breakdowns, and the
cleanup estimate: cleanup candidates and estimated mailable
open leads after cleaning. It is an estimate from the
export, not a Salesforce report.

## Health score

```text
health = max(0, 100 - (100 * errors + 20 * warnings) // leads)
```

One error per lead scores 0. A clean file scores 100.
The score is a triage number for comparing exports over
time, not a grade.

## Judgment calls

* A converted lead is never a cleanup candidate, however
  stale the record. Deleting converted history to tidy a
  report is worse than a stale row. Conversion
  contradictions are errors to fix in place instead.
* Duplicates are reported three ways. Exact email after
  case folding is an error. The same inbox after plus-tag
  stripping, the same phone under another email, and the
  same name at the same company are warnings, because each
  can occasionally be legitimate and the merge decision is
  a human one.
* Free-mail is flagged when a company is attached, which
  on Salesforce leads is nearly always, because Company is
  a required field and the B2B mismatch is the problem, not
  gmail.com itself. The summary share still shows how much
  of the export is free-mail.
* Thresholds are inclusive: exactly 90 days since last
  activity is stale, and a New lead exactly 7 days old with
  no activity is never contacted. Both are configurable,
  because lead staleness runs faster than contact staleness
  and speed to lead is measured in days, not months.
* Too new to judge: a New lead inside the new-lead window
  with no activity is not flagged. New leads get the full
  window to be touched.
* Opted-out and do-not-call leads get the consent finding,
  not a pile-on. Silence checks skip them because nobody
  should be chasing them anyway; the finding that matters
  is keeping them out of sends, sequences and diallers.
* Unknown statuses and ratings are warnings, not errors.
  Salesforce picklists are customisable, so the tool asks
  you to confirm the value is deliberate rather than
  assuming a typo.
* Checkbox values are never guessed. An unreadable
  `HasOptedOutOfEmail` warns as unknown instead of being
  read as false, because the wrong guess is a compliance
  incident.
* The typo, disposable and free-mail lists are small and
  built in, on purpose. They catch the obvious cases
  offline with no network and no blocklist feed to go
  stale. They do not replace mailbox verification for the
  rest.
* `--cleanup-out` writes a review file and sends nothing.
  Role addresses, plus-tag duplicates and missing-field
  warnings are not candidates, because all can be fixed in
  place. Invalid, mistyped, disposable, exact-duplicate,
  unreachable, opted-out, do-not-call, never-contacted and
  stale non-converted leads are. A lead with no email is
  listed by name, because an unreachable lead is exactly
  what a human needs to review.
* The as-of date defaults to the newest date in the file
  rather than today, so re-running last month's export
  next month gives the same answer. The report prints the
  date and where it came from, and `--as-of` overrides.
* Optional columns that are absent entirely switch their
  checks off: no owner column means no missing-owner
  findings, and likewise for company, phone, status,
  rating, conversion, consent, dates and source.

## Development

```bash
python3 -m unittest discover -s tests
```

156 tests, zero dependencies. Samples live in `samples/`
and are covered by the test suite, so the numbers in this
README cannot drift silently.

## License

MIT. Copyright (c) 2026 Amir Hussain.
