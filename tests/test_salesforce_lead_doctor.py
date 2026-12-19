import csv
import io
import json
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from datetime import date

sys.path.insert(
    0, os.path.join(os.path.dirname(__file__), ".."))
import salesforce_lead_doctor as doctor

ROOT = os.path.join(os.path.dirname(__file__), "..")
SAMPLES = os.path.join(ROOT, "samples")

_counter = [0]


def make_row(**overrides):
    """A clean open lead; override one thing per test."""
    _counter[0] += 1
    n = _counter[0]
    row = {
        "_row": n + 1, "_extra_cells": 0,
        "lead_id": "00Q%012d" % n,
        "first_name": "Lead%d" % n, "last_name": "Person%d" % n,
        "full_name": "", "company": "Company %d" % n,
        "email": "lead%d@company%d.example.com" % (n, n),
        "phone": "+1 415 555 %04d" % (1000 + n),
        "mobile": "", "status": "Working - Contacted",
        "lead_source": "Web", "rating": "Warm",
        "industry": "Technology", "annual_revenue": "1200000",
        "employees": "45", "is_converted": "false",
        "converted_date": "",
        "created": "2026-11-02T09:14:00.000+0000",
        "last_activity": "2026-12-15",
        "last_modified": "2026-12-15",
        "owner": "005000000000001", "title": "Manager",
        "website": "", "city": "Austin", "state": "TX",
        "country": "US", "postal_code": "78701",
        "do_not_call": "false", "email_opt_out": "false",
        "description": "",
    }
    row.update(overrides)
    return row


def codes(rows, **opts):
    opts.setdefault("as_of", date(2026, 12, 17))
    return [f.code for f in doctor.audit(rows, opts)]


def one(**overrides):
    return codes([make_row(**overrides)])


class TestEmailHelpers(unittest.TestCase):
    def test_valid_email(self):
        self.assertIsNone(doctor.email_problem("a@b.example.com"))

    def test_missing_at(self):
        self.assertIn("exactly one @",
                      doctor.email_problem("not-an-email"))

    def test_double_at(self):
        self.assertIsNotNone(doctor.email_problem("a@b@c.com"))

    def test_consecutive_dots(self):
        self.assertIn("consecutive dots",
                      doctor.email_problem("a..b@c.com"))

    def test_leading_dot_local(self):
        self.assertIsNotNone(doctor.email_problem(".a@c.com"))

    def test_short_tld(self):
        self.assertIsNotNone(doctor.email_problem("a@c.x"))

    def test_numeric_tld(self):
        self.assertIsNotNone(doctor.email_problem("a@c.123"))

    def test_blank_email(self):
        self.assertEqual(doctor.email_problem(""), "blank")

    def test_plus_tag_normalisation(self):
        self.assertEqual(
            doctor.normalized_email("Dave+Shop@Delta.com"),
            "dave@delta.com")

    def test_exact_normalisation_keeps_plus(self):
        self.assertEqual(
            doctor.normalized_email("Dave+Shop@Delta.com",
                                    strip_plus=False),
            "dave+shop@delta.com")

    def test_split_email_no_at(self):
        self.assertEqual(doctor.split_email("Nope"), ("nope", ""))


class TestPhoneHelpers(unittest.TestCase):
    def test_us_phone_ok(self):
        self.assertIsNone(doctor.phone_problem("+1 415 555 0132"))

    def test_international_phone_ok(self):
        self.assertIsNone(doctor.phone_problem("+49 30 5550 1234"))

    def test_short_phone(self):
        self.assertIn("only 3 digits", doctor.phone_problem("123"))

    def test_long_phone(self):
        self.assertIn("E.164",
                      doctor.phone_problem("1" * 16))

    def test_letters_phone(self):
        self.assertIsNotNone(doctor.phone_problem("call-me-now"))

    def test_blank_phone_ok(self):
        self.assertIsNone(doctor.phone_problem(""))

    def test_normalized_us_country_code(self):
        self.assertEqual(
            doctor.normalized_phone("+1 (415) 555-0132"),
            doctor.normalized_phone("415.555.0132"))


class TestParseHelpers(unittest.TestCase):
    def test_parse_bool_true_variants(self):
        for value in ("true", "TRUE", "Yes", "1", "y"):
            self.assertIs(doctor.parse_bool(value), True)

    def test_parse_bool_false_variants(self):
        for value in ("false", "FALSE", "No", "0", "n"):
            self.assertIs(doctor.parse_bool(value), False)

    def test_parse_bool_unknown(self):
        self.assertIsNone(doctor.parse_bool("maybe"))

    def test_parse_bool_blank(self):
        self.assertIsNone(doctor.parse_bool(""))

    def test_parse_iso_datetime(self):
        self.assertEqual(
            doctor.parse_date("2026-12-18T10:00:00.000+0000"),
            date(2026, 12, 18))

    def test_parse_report_datetime(self):
        self.assertEqual(
            doctor.parse_date("12/18/2026 10:00 AM"),
            date(2026, 12, 18))

    def test_parse_plain_date(self):
        self.assertEqual(doctor.parse_date("2026-12-18"),
                         date(2026, 12, 18))

    def test_parse_epoch_seconds(self):
        self.assertEqual(doctor.parse_date("1766016000"),
                         date(2025, 12, 18))

    def test_parse_garbage_date(self):
        self.assertIsNone(doctor.parse_date("not-a-date"))

    def test_parse_number_currency(self):
        self.assertEqual(doctor.parse_number("$1,200,000"),
                         1200000.0)

    def test_parse_number_m_suffix(self):
        self.assertEqual(doctor.parse_number("1.2m"), 1200000.0)

    def test_parse_number_garbage(self):
        self.assertIsNone(doctor.parse_number("many"))

    def test_website_domain_url(self):
        self.assertEqual(
            doctor.website_domain("https://www.acme.com/about"),
            "acme.com")

    def test_website_domain_bare(self):
        self.assertEqual(doctor.website_domain("acme.com"),
                         "acme.com")

    def test_website_domain_invalid(self):
        self.assertIsNone(doctor.website_domain("not a url"))

    def test_website_domain_no_tld(self):
        self.assertIsNone(doctor.website_domain("localhost"))

    def test_domains_match_subdomain(self):
        self.assertTrue(
            doctor.domains_match("mail.acme.com", "acme.com"))

    def test_domains_match_false(self):
        self.assertFalse(
            doctor.domains_match("acme.com", "other.com"))

    def test_created_cluster_minute(self):
        self.assertEqual(
            doctor.created_cluster_key(
                "2026-12-01T09:00:47.000+0000"),
            "2026-12-01 09:00")

    def test_normalize_header(self):
        self.assertEqual(
            doctor.normalize_header("HasOptedOutOfEmail"),
            doctor.normalize_header("has opted out of email"))


class TestRequiredAndIdentity(unittest.TestCase):
    def test_clean_row_no_findings(self):
        self.assertEqual(one(), [])

    def test_missing_last_name(self):
        self.assertIn("missing_last_name", one(last_name=""))

    def test_full_name_covers_last_name(self):
        self.assertNotIn(
            "missing_last_name",
            one(last_name="", first_name="",
                full_name="Alice Anderson"))

    def test_placeholder_last_name(self):
        self.assertIn("placeholder_last_name",
                      one(last_name="Test"))

    def test_missing_first_name(self):
        self.assertIn("missing_first_name", one(first_name=""))

    def test_missing_company(self):
        self.assertIn("missing_company", one(company=""))

    def test_placeholder_company(self):
        self.assertIn("placeholder_company",
                      one(company="Unknown"))

    def test_invalid_lead_id(self):
        self.assertIn("invalid_lead_id", one(lead_id="XYZ123"))

    def test_18_char_lead_id_ok(self):
        self.assertNotIn(
            "invalid_lead_id",
            one(lead_id="00Q000000000001AAA"))

    def test_blank_lead_id_not_flagged(self):
        self.assertNotIn("invalid_lead_id", one(lead_id=""))

    def test_duplicate_lead_id(self):
        rows = [make_row(lead_id="00Q000000000001"),
                make_row(lead_id="00Q000000000001")]
        self.assertIn("duplicate_lead_id", codes(rows))

    def test_bad_row_extra_cells(self):
        self.assertIn("bad_row", one(_extra_cells=2))


class TestReachability(unittest.TestCase):
    def test_invalid_email(self):
        self.assertIn("invalid_email", one(email="nope"))

    def test_unreachable_lead(self):
        found = one(email="", phone="", mobile="")
        self.assertIn("unreachable_lead", found)
        self.assertNotIn("missing_email", found)
        self.assertNotIn("missing_phone", found)

    def test_missing_email_with_phone(self):
        self.assertIn("missing_email", one(email=""))

    def test_missing_phone_with_email(self):
        self.assertIn("missing_phone", one(phone=""))

    def test_mobile_covers_phone(self):
        self.assertNotIn(
            "missing_phone",
            one(phone="", mobile="+1 415 555 0132"))

    def test_invalid_phone(self):
        self.assertIn("invalid_phone", one(phone="123"))

    def test_invalid_mobile(self):
        self.assertIn("invalid_mobile", one(mobile="abc"))


class TestAddressQuality(unittest.TestCase):
    def test_domain_typo(self):
        self.assertIn("domain_typo", one(email="bob@gmial.com"))

    def test_domain_typo_names_correction(self):
        findings = doctor.audit(
            [make_row(email="bob@gmial.com")],
            {"as_of": date(2026, 12, 17)})
        typo = [f for f in findings
                if f.code == "domain_typo"][0]
        self.assertIn("gmail.com", typo.message)

    def test_role_address(self):
        self.assertIn(
            "role_address",
            one(email="info@acme.example.com",
                website="acme.example.com"))

    def test_disposable_domain(self):
        self.assertIn("disposable_domain",
                      one(email="judy@mailinator.com"))

    def test_free_mail_company_lead(self):
        self.assertIn("free_mail_company_lead",
                      one(email="mia@gmail.com"))

    def test_free_mail_no_company_not_flagged(self):
        found = one(email="mia@gmail.com", company="")
        self.assertNotIn("free_mail_company_lead", found)


class TestDuplicates(unittest.TestCase):
    def test_duplicate_email_case_folded(self):
        rows = [make_row(email="CAROL@gamma.example.com"),
                make_row(email="carol@gamma.example.com")]
        self.assertIn("duplicate_email", codes(rows))

    def test_duplicate_plus_tag(self):
        rows = [make_row(email="dave+shop@delta.example.com"),
                make_row(email="dave@delta.example.com")]
        found = codes(rows)
        self.assertIn("duplicate_plus_tag", found)
        self.assertNotIn("duplicate_email", found)

    def test_duplicate_phone_formatting(self):
        rows = [make_row(phone="+1 415 555 0132"),
                make_row(phone="415.555.0132")]
        self.assertIn("duplicate_phone", codes(rows))

    def test_duplicate_phone_via_mobile(self):
        rows = [make_row(phone="+1 415 555 0132"),
                make_row(phone="", mobile="+1 (415) 555-0132")]
        self.assertIn("duplicate_phone", codes(rows))

    def test_same_phone_same_email_not_duplicate_phone(self):
        rows = [make_row(email="a@acme.example.com",
                         phone="+1 415 555 0132"),
                make_row(email="a@acme.example.com",
                         phone="+1 415 555 0132")]
        found = codes(rows)
        self.assertIn("duplicate_email", found)
        self.assertNotIn("duplicate_phone", found)

    def test_probable_duplicate_name_company(self):
        rows = [make_row(first_name="Sam", last_name="Smith",
                         company="Acme Ltd",
                         email="sam@acme.example.com"),
                make_row(first_name="Sam", last_name="Smith",
                         company="Acme Ltd",
                         email="s.smith@acme.example.com")]
        self.assertIn("probable_duplicate", codes(rows))

    def test_same_name_different_company_ok(self):
        rows = [make_row(first_name="Sam", last_name="Smith",
                         company="Acme Ltd"),
                make_row(first_name="Sam", last_name="Smith",
                         company="Beta Ltd")]
        self.assertNotIn("probable_duplicate", codes(rows))


class TestConversion(unittest.TestCase):
    def test_converted_open_status(self):
        self.assertIn(
            "converted_open_status",
            one(is_converted="true",
                converted_date="2026-12-01",
                last_activity="2026-11-28"))

    def test_converted_closed_clean(self):
        self.assertEqual(
            one(is_converted="true",
                status="Closed - Converted",
                converted_date="2026-12-01",
                last_activity="2026-11-28"), [])

    def test_closed_converted_not_flagged(self):
        self.assertIn(
            "closed_converted_not_flagged",
            one(status="Closed - Converted",
                converted_date="2026-12-01",
                last_activity="2026-11-28"))

    def test_converted_no_date(self):
        self.assertIn(
            "converted_no_date",
            one(is_converted="true",
                status="Closed - Converted",
                last_activity="2026-11-28"))

    def test_converted_date_not_converted(self):
        self.assertIn(
            "converted_date_not_converted",
            one(status="Closed - Not Converted", rating="Cold",
                converted_date="2026-11-25",
                last_activity="2026-11-20"))

    def test_converted_before_created(self):
        self.assertIn(
            "converted_before_created",
            one(is_converted="true",
                status="Closed - Converted",
                converted_date="2026-10-01",
                last_activity=""))

    def test_activity_after_conversion(self):
        self.assertIn(
            "activity_after_conversion",
            one(is_converted="true",
                status="Closed - Converted",
                converted_date="2026-12-01",
                last_activity="2026-12-10"))

    def test_hot_rejected_lead(self):
        self.assertIn(
            "hot_rejected_lead",
            one(status="Unqualified", rating="Hot"))

    def test_cold_rejected_lead_ok(self):
        self.assertNotIn(
            "hot_rejected_lead",
            one(status="Unqualified", rating="Cold"))


class TestStatusRatingConsent(unittest.TestCase):
    def test_missing_status(self):
        self.assertIn("missing_status", one(status=""))

    def test_unknown_status(self):
        self.assertIn("unknown_status", one(status="Partner"))

    def test_custom_open_status_ok(self):
        self.assertNotIn("unknown_status",
                         one(status="Nurturing"))

    def test_unknown_rating(self):
        self.assertIn("unknown_rating", one(rating="Blazing"))

    def test_blank_rating_not_flagged(self):
        self.assertNotIn("unknown_rating", one(rating=""))

    def test_email_opt_out_open(self):
        self.assertIn("email_opt_out_open",
                      one(email_opt_out="true"))

    def test_email_opt_out_closed_ok(self):
        self.assertNotIn(
            "email_opt_out_open",
            one(email_opt_out="true",
                status="Closed - Not Converted", rating="Cold"))

    def test_do_not_call_open(self):
        self.assertIn("do_not_call_open", one(do_not_call="true"))

    def test_do_not_call_closed_ok(self):
        self.assertNotIn(
            "do_not_call_open",
            one(do_not_call="true",
                status="Closed - Not Converted", rating="Cold"))

    def test_unknown_boolean_value(self):
        self.assertIn("unknown_boolean_value",
                      one(email_opt_out="maybe"))

    def test_missing_owner(self):
        self.assertIn("missing_owner", one(owner=""))

    def test_missing_lead_source(self):
        self.assertIn("missing_lead_source", one(lead_source=""))


class TestWebsiteAndFirmographics(unittest.TestCase):
    def test_website_email_mismatch(self):
        self.assertIn(
            "website_email_mismatch",
            one(email="peter@acme.example.com",
                website="other.example.com"))

    def test_website_subdomain_match_ok(self):
        self.assertNotIn(
            "website_email_mismatch",
            one(email="peter@mail.acme.example.com",
                website="acme.example.com"))

    def test_free_mail_skips_mismatch(self):
        found = one(email="mia@gmail.com",
                    website="mu.example.com")
        self.assertNotIn("website_email_mismatch", found)
        self.assertIn("free_mail_company_lead", found)

    def test_invalid_website(self):
        self.assertIn("invalid_website",
                      one(website="not a url"))

    def test_invalid_annual_revenue(self):
        self.assertIn("invalid_annual_revenue",
                      one(annual_revenue="lots"))

    def test_negative_annual_revenue(self):
        self.assertIn("negative_annual_revenue",
                      one(annual_revenue="-5000"))

    def test_zero_annual_revenue(self):
        self.assertIn("zero_annual_revenue",
                      one(annual_revenue="0"))

    def test_currency_revenue_ok(self):
        self.assertEqual(one(annual_revenue="$1,200,000"), [])

    def test_invalid_employee_count_text(self):
        self.assertIn("invalid_employee_count",
                      one(employees="many"))

    def test_fractional_employee_count(self):
        self.assertIn("invalid_employee_count",
                      one(employees="4.5"))

    def test_zero_employee_count(self):
        self.assertIn("zero_employee_count", one(employees="0"))

    def test_invalid_us_zip(self):
        self.assertIn("invalid_postal_code",
                      one(postal_code="1234"))

    def test_zip_plus_four_ok(self):
        self.assertNotIn("invalid_postal_code",
                         one(postal_code="78701-1234"))

    def test_non_us_postal_not_judged(self):
        self.assertNotIn(
            "invalid_postal_code",
            one(country="GB", postal_code="SW1A 1AA"))


class TestDatesAndStaleness(unittest.TestCase):
    def test_invalid_date(self):
        self.assertIn("invalid_date", one(created="not-a-date"))

    def test_future_date_with_as_of(self):
        self.assertIn(
            "future_date",
            one(last_activity="2026-12-20",
                last_modified="2026-12-15"))

    def test_missing_created_date(self):
        self.assertIn("missing_created_date", one(created=""))

    def test_activity_before_created(self):
        self.assertIn(
            "activity_before_created",
            one(created="2026-12-01T09:00:00.000+0000",
                last_activity="2026-11-01"))

    def test_modified_before_created(self):
        self.assertIn(
            "modified_before_created",
            one(created="2026-12-01T09:00:00.000+0000",
                last_activity="2026-12-10",
                last_modified="2026-11-01"))

    def test_stale_open_lead(self):
        self.assertIn("stale_open_lead",
                      one(last_activity="2026-08-01"))

    def test_stale_boundary_exactly_90(self):
        self.assertIn("stale_open_lead",
                      one(last_activity="2026-09-18"))

    def test_not_stale_at_89_days(self):
        self.assertNotIn("stale_open_lead",
                         one(last_activity="2026-09-19"))

    def test_stale_window_configurable(self):
        rows = [make_row(last_activity="2026-11-01")]
        self.assertNotIn("stale_open_lead", codes(rows))
        self.assertIn("stale_open_lead",
                      codes(rows, stale_days=30))

    def test_closed_lead_not_stale(self):
        self.assertNotIn(
            "stale_open_lead",
            one(status="Closed - Not Converted", rating="Cold",
                last_activity="2026-01-01"))

    def test_opted_out_skips_stale(self):
        found = one(email_opt_out="true",
                    last_activity="2026-01-01")
        self.assertIn("email_opt_out_open", found)
        self.assertNotIn("stale_open_lead", found)

    def test_never_contacted_new(self):
        self.assertIn(
            "never_contacted_new",
            one(status="New", last_activity="",
                created="2026-11-17T09:00:00.000+0000",
                last_modified="2026-11-17"))

    def test_new_lead_too_new_to_judge(self):
        self.assertNotIn(
            "never_contacted_new",
            one(status="New", last_activity="",
                created="2026-12-15T09:00:00.000+0000",
                last_modified="2026-12-15"))

    def test_new_lead_boundary_exactly_7(self):
        self.assertIn(
            "never_contacted_new",
            one(status="New", last_activity="",
                created="2026-12-10T09:00:00.000+0000",
                last_modified="2026-12-10"))

    def test_new_lead_window_configurable(self):
        rows = [make_row(status="New", last_activity="",
                         created="2026-12-05T09:00:00.000+0000",
                         last_modified="2026-12-05")]
        self.assertIn("never_contacted_new", codes(rows))
        self.assertNotIn("never_contacted_new",
                         codes(rows, new_lead_days=30))

    def test_open_no_activity_ever_stale(self):
        self.assertIn(
            "stale_open_lead",
            one(last_activity="",
                created="2026-05-01T09:00:00.000+0000",
                last_modified="2026-05-01"))

    def test_hot_lead_stale(self):
        found = one(rating="Hot", last_activity="2026-08-01")
        self.assertIn("stale_open_lead", found)
        self.assertIn("hot_lead_stale", found)

    def test_warm_lead_stale_no_hot_finding(self):
        self.assertNotIn(
            "hot_lead_stale",
            one(rating="Warm", last_activity="2026-08-01"))

    def test_as_of_defaults_to_newest_date(self):
        rows = [make_row(last_activity="2026-10-01",
                         last_modified="2026-10-01")]
        findings = doctor.audit(rows, {})
        self.assertEqual(rows[0]["_as_of"], date(2026, 11, 2))
        self.assertNotIn("stale_open_lead",
                         [f.code for f in findings])


class TestBulkImport(unittest.TestCase):
    def bulk_rows(self, count, total):
        rows = []
        for i in range(count):
            rows.append(make_row(
                created="2026-12-01T09:00:%02d.000+0000" % i,
                last_activity="2026-12-15"))
        for i in range(total - count):
            rows.append(make_row(
                created="2026-11-%02dT10:00:00.000+0000"
                        % (i + 2)))
        return rows

    def test_bulk_import_smell(self):
        self.assertIn("bulk_import_smell",
                      codes(self.bulk_rows(10, 20)))

    def test_bulk_below_threshold(self):
        self.assertNotIn("bulk_import_smell",
                         codes(self.bulk_rows(9, 20)))

    def test_bulk_below_share(self):
        self.assertNotIn("bulk_import_smell",
                         codes(self.bulk_rows(10, 60)))

    def test_bulk_threshold_configurable(self):
        self.assertIn(
            "bulk_import_smell",
            codes(self.bulk_rows(5, 10), bulk_threshold=5))


class TestAbsentColumns(unittest.TestCase):
    def test_absent_owner_column_switches_off(self):
        rows = [make_row(owner="")]
        self.assertNotIn(
            "missing_owner",
            codes(rows, has_owner_column=False))

    def test_absent_company_column_switches_off(self):
        rows = [make_row(company="")]
        self.assertNotIn(
            "missing_company",
            codes(rows, has_company_column=False))

    def test_absent_status_column_switches_off(self):
        rows = [make_row(status="")]
        self.assertNotIn(
            "missing_status",
            codes(rows, has_status_column=False))

    def test_absent_activity_column_no_stale(self):
        rows = [make_row(status="New", last_activity="",
                         created="2026-01-01T09:00:00.000+0000",
                         last_modified="2026-01-01")]
        self.assertNotIn(
            "never_contacted_new",
            codes(rows, has_last_activity_column=False))


class TestCleanupAndSummary(unittest.TestCase):
    def test_converted_never_cleanup(self):
        rows = [make_row(email="bob@gmial.com",
                         is_converted="true",
                         status="Closed - Converted",
                         converted_date="2026-12-01",
                         last_activity="2026-11-28")]
        findings = doctor.audit(
            rows, {"as_of": date(2026, 12, 17)})
        self.assertEqual(
            doctor.cleanup_candidates(rows, findings), [])

    def test_opted_out_is_cleanup_candidate(self):
        rows = [make_row(email_opt_out="true")]
        findings = doctor.audit(
            rows, {"as_of": date(2026, 12, 17)})
        candidates = doctor.cleanup_candidates(rows, findings)
        self.assertEqual(len(candidates), 1)
        self.assertIn("email_opt_out_open",
                      candidates[0]["codes"])

    def test_unreachable_is_cleanup_candidate(self):
        rows = [make_row(email="", phone="", mobile="")]
        findings = doctor.audit(
            rows, {"as_of": date(2026, 12, 17)})
        candidates = doctor.cleanup_candidates(rows, findings)
        self.assertEqual(len(candidates), 1)
        self.assertEqual(candidates[0]["email"], "")

    def test_owner_breakdown(self):
        rows = [make_row(owner="Ada", last_activity="2026-01-01"),
                make_row(owner="Ada", email=""),
                make_row(owner="Ben", status="New", last_activity="", phone=""),
                make_row(owner="", phone="", mobile="+1 303 555 7654")]
        opts = {"as_of": date(2026, 12, 17)}
        findings = doctor.audit(rows, opts)
        summary = doctor.summarize(rows, findings, opts)
        self.assertEqual(summary["by_owner"], {
            "Ada": {"leads": 2, "open": 2, "stale": 1, "never_contacted_new": 0,
                    "missing_email": 1, "missing_phone": 0, "cleanup_candidates": 1},
            "Ben": {"leads": 1, "open": 1, "stale": 0, "never_contacted_new": 1,
                    "missing_email": 0, "missing_phone": 1, "cleanup_candidates": 1},
            "(unowned)": {"leads": 1, "open": 1, "stale": 0, "never_contacted_new": 0,
                          "missing_email": 0, "missing_phone": 0, "cleanup_candidates": 0},
        })
        self.assertIn("Ada: leads 2, open 2, stale 1",
                      doctor.render_text(summary, findings, dict(opts, verbose=True)))

    def test_no_owner_column_omits_breakdown(self):
        rows = [make_row()]
        opts = {"as_of": date(2026, 12, 17), "has_owner_column": False}
        findings = doctor.audit(rows, opts)
        summary = doctor.summarize(rows, findings, opts)
        self.assertNotIn("by_owner", summary)
        self.assertNotIn("By owner:", doctor.render_text(summary, findings, dict(opts, verbose=True)))

    def test_health_score_formula(self):
        rows = [make_row(email="nope"), make_row()]
        findings = doctor.audit(
            rows, {"as_of": date(2026, 12, 17)})
        summary = doctor.summarize(rows, findings, {})
        self.assertEqual(summary["errors"], 1)
        self.assertEqual(summary["health_score"], 50)

    def test_summary_counts(self):
        rows = [make_row(),
                make_row(status="Closed - Converted",
                         is_converted="true",
                         converted_date="2026-12-01",
                         last_activity="2026-11-28"),
                make_row(email_opt_out="true",
                         do_not_call="true")]
        findings = doctor.audit(
            rows, {"as_of": date(2026, 12, 17)})
        summary = doctor.summarize(rows, findings, {})
        self.assertEqual(summary["leads"], 3)
        self.assertEqual(summary["open_leads"], 2)
        self.assertEqual(summary["converted_leads"], 1)
        self.assertEqual(summary["opted_out"], 1)
        self.assertEqual(summary["do_not_call"], 1)
        self.assertEqual(summary["mailable"], 1)
        self.assertEqual(summary["callable"], 1)


def run_cli(argv):
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        code = doctor.main(argv)
    return code, out.getvalue(), err.getvalue()


class TestCliAndSamples(unittest.TestCase):
    def test_clean_sample(self):
        code, out, _ = run_cli(
            [os.path.join(SAMPLES, "clean.csv")])
        self.assertEqual(code, 0)
        self.assertIn("Leads: 8", out)
        self.assertIn("Health score: 100/100", out)
        self.assertIn("Errors: 0  Warnings: 0", out)

    def test_warnings_only_sample(self):
        path = os.path.join(SAMPLES, "warnings-only.csv")
        code, out, _ = run_cli([path])
        self.assertEqual(code, 0)
        self.assertIn("Errors: 0  Warnings: 10", out)
        self.assertIn("Health score: 75/100", out)
        strict_code, _, _ = run_cli([path, "--strict"])
        self.assertEqual(strict_code, 1)

    def test_sample_counts(self):
        code, out, _ = run_cli(
            [os.path.join(SAMPLES, "sample.csv")])
        self.assertEqual(code, 1)
        self.assertIn("Leads: 28", out)
        self.assertIn("Errors: 9  Warnings: 29", out)
        self.assertIn("Health score: 48/100", out)
        self.assertIn("Cleanup candidates: 8", out)

    def test_json_format(self):
        code, out, _ = run_cli(
            [os.path.join(SAMPLES, "sample.csv"), "--json"])
        payload = json.loads(out)
        self.assertEqual(payload["tool"],
                         "salesforce-lead-doctor")
        self.assertEqual(payload["summary"]["leads"], 28)
        self.assertEqual(len(payload["findings"]), 38)

    def test_csv_format(self):
        code, out, _ = run_cli(
            [os.path.join(SAMPLES, "sample.csv"),
             "--format", "csv"])
        rows = list(csv.reader(io.StringIO(out)))
        self.assertEqual(rows[0], ["severity", "code", "row",
                                   "lead", "message", "fix"])
        self.assertEqual(len(rows), 39)

    def test_fail_on_never(self):
        code, _, _ = run_cli(
            [os.path.join(SAMPLES, "sample.csv"),
             "--fail-on", "never"])
        self.assertEqual(code, 0)

    def test_fail_on_warning(self):
        code, _, _ = run_cli(
            [os.path.join(SAMPLES, "warnings-only.csv"),
             "--fail-on", "warning"])
        self.assertEqual(code, 1)

    def test_check_flag(self):
        code, _, _ = run_cli(
            [os.path.join(SAMPLES, "warnings-only.csv"),
             "--check"])
        self.assertEqual(code, 0)
        code, _, _ = run_cli(
            [os.path.join(SAMPLES, "sample.csv"), "--check"])
        self.assertEqual(code, 1)

    def test_missing_file_exit_2(self):
        code, _, err = run_cli(["/nonexistent/leads.csv"])
        self.assertEqual(code, 2)
        self.assertIn("cannot read", err)

    def test_not_a_leads_export_exit_2(self):
        with tempfile.NamedTemporaryFile(
                "w", suffix=".csv", delete=False) as fh:
            fh.write("Fruit,Colour\nApple,Red\n")
            path = fh.name
        try:
            code, _, err = run_cli([path])
            self.assertEqual(code, 2)
            self.assertIn("Salesforce Leads", err)
        finally:
            os.unlink(path)

    def test_empty_file_exit_2(self):
        with tempfile.NamedTemporaryFile(
                "w", suffix=".csv", delete=False) as fh:
            path = fh.name
        try:
            code, _, _ = run_cli([path])
            self.assertEqual(code, 2)
        finally:
            os.unlink(path)

    def test_report_labels_headers(self):
        with tempfile.NamedTemporaryFile(
                "w", suffix=".csv", delete=False,
                newline="") as fh:
            fh.write(
                "Lead ID,First Name,Last Name,Company,Email,"
                "Phone,Lead Status,Lead Source,Rating,"
                "Created Date,Last Activity Date,Owner,"
                "Do Not Call,Email Opt Out\n")
            fh.write(
                "00Q000000000001,Alice,Anderson,Acme Ltd,"
                "alice@acme.example.com,+1 415 555 0132,"
                "Working - Contacted,Web,Warm,2026-11-02,"
                "2026-12-15,Sarah Khan,false,false\n")
            path = fh.name
        try:
            code, out, _ = run_cli([path])
            self.assertEqual(code, 0)
            self.assertIn("Health score: 100/100", out)
        finally:
            os.unlink(path)

    def test_cleanup_out_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = os.path.join(tmp, "cleanup.csv")
            code, _, _ = run_cli(
                [os.path.join(SAMPLES, "sample.csv"),
                 "--cleanup-out", target])
            self.assertEqual(code, 1)
            with open(target, newline="") as fh:
                rows = list(csv.DictReader(fh))
            self.assertEqual(len(rows), 8)
            reasons = ";".join(r["reasons"] for r in rows)
            self.assertIn("duplicate_email", reasons)
            self.assertIn("email_opt_out_open", reasons)

    def test_suppress_out_alias(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = os.path.join(tmp, "suppress.csv")
            run_cli([os.path.join(SAMPLES, "warnings-only.csv"),
                     "--suppress-out", target])
            self.assertTrue(os.path.exists(target))

    def test_out_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = os.path.join(tmp, "report.txt")
            code, out, _ = run_cli(
                [os.path.join(SAMPLES, "clean.csv"),
                 "--out", target])
            self.assertEqual(code, 0)
            self.assertEqual(out, "")
            with open(target) as fh:
                self.assertIn("Health score: 100/100",
                              fh.read())

    def test_as_of_flag(self):
        code, out, _ = run_cli(
            [os.path.join(SAMPLES, "clean.csv"),
             "--as-of", "2027-06-01"])
        self.assertIn("As of: 2027-06-01 (--as-of flag)", out)

    def test_verbose_shows_all(self):
        code, out, _ = run_cli(
            [os.path.join(SAMPLES, "sample.csv"), "--verbose"])
        self.assertNotIn("use --verbose", out)

    def test_max_examples_zero(self):
        code, out, _ = run_cli(
            [os.path.join(SAMPLES, "sample.csv"),
             "--max-examples", "0"])
        self.assertIn("and 1 more", out)

    def test_bad_stale_days_rejected(self):
        with self.assertRaises(SystemExit):
            with redirect_stderr(io.StringIO()):
                doctor.main(
                    [os.path.join(SAMPLES, "clean.csv"),
                     "--stale-days", "0"])


if __name__ == "__main__":
    unittest.main()
