import datetime as dt
import importlib
import unittest
from unittest.mock import patch

import alegrapy
from alegrapy import AlegraClient, RetryPolicy

_CREATE_ONCE_TIME = importlib.import_module("alegrapy._create_once").time

MARKER = "alegrapy:dedup:doc-1"


class _Base(unittest.TestCase):

    def setUp(self):
        self.client = AlegraClient(user="u", token="t", retry=RetryPolicy(max_retries=0))
        self.calls = []

    def _wire(self, posts=(), lookups=()):
        posts_iter = iter(posts)
        lookups_iter = iter(lookups)

        def query(method, url, **kwargs):
            self.calls.append((method.lower(), url, kwargs))
            item = next(posts_iter if method.lower() == "post" else lookups_iter)
            if isinstance(item, Exception):
                raise item
            return item

        self.client.query = query

    def _params_of(self, method):
        return [call[2] for call in self.calls if call[0] == method]

    @staticmethod
    def _params(**extra):
        base = {"date": "2026-12-01", "provider": "546", "purchases": {"categories": []}}
        base.update(extra)
        return base


class TestBillsReconcile(_Base):

    def test_queries_every_document_type_of_the_provider_newest_first(self):
        bill = {"id": "5", "provider": {"id": "546"}, "observations": f"x\n{MARKER}"}
        self._wire(lookups=[[bill]])

        self.assertIs(bill, self.client.bills.reconcile("doc-1", 546))

        self.assertEqual(
            {"start": 0, "limit": 30, "type": "all", "client_id": 546,
             "order_field": "date", "order_direction": "DESC"},
            self._params_of("get")[0]["params"],
        )

    def test_scans_the_given_day_first_and_falls_back_to_the_newest(self):
        bill = {"id": "5", "observations": MARKER}
        self._wire(lookups=[[], [bill]])

        found = self.client.bills.reconcile("doc-1", "546", date=dt.date(2026, 12, 1))

        self.assertIs(bill, found)
        first, second = (call["params"] for call in self._params_of("get"))
        self.assertEqual("2026-12-01", first["date"])
        self.assertNotIn("date", second)

    def test_rechecks_the_provider_when_the_record_carries_it(self):
        other = {"id": "1", "provider": {"id": "9"}, "observations": MARKER}
        nobody = {"id": "2", "provider": None, "observations": MARKER}
        unmarked = {"id": "3", "provider": {"id": "546"}, "observations": "alegrapy:dedup:doc-10"}
        keyless = {"id": "4", "observations": MARKER}
        self._wire(lookups=[[other, nobody, unmarked, keyless]])

        self.assertIs(keyless, self.client.bills.reconcile("doc-1", "546"))

    def test_lookup_pages_bounds_the_scan(self):
        page = [{"id": str(i)} for i in range(30)]
        self._wire(lookups=[page])

        self.assertIsNone(self.client.bills.reconcile("doc-1", "546", 1))
        self.assertEqual(1, len(self.calls))

    def test_invalid_input_sends_nothing(self):
        self._wire()
        for args, kwargs in (
            (("bad key", "546"), {}),
            (("doc-1", "1/../x"), {}),
            (("doc-1", "546", 0), {}),
            (("doc-1", "546"), {"date": "01/12/2026"}),
        ):
            with self.subTest(args=args, kwargs=kwargs), self.assertRaises(ValueError):
                self.client.bills.reconcile(*args, **kwargs)
        self.assertEqual([], self.calls)


class TestBillsCreateOnce(_Base):

    def test_posts_once_with_the_marker_and_reports_the_outcome(self):
        created = {"id": "7"}
        self._wire(posts=[created], lookups=[[], []])

        result = self.client.bills.create_once(
            self._params(observations="nota"), "doc-1", with_outcome=True
        )

        self.assertEqual((created, "created"), (result.record, result.outcome.value))
        self.assertEqual(f"nota\n{MARKER}", self._params_of("post")[0]["data"]["observations"])
        self.assertEqual("2026-12-01", self._params_of("get")[0]["params"]["date"])

    def test_existing_document_is_returned_without_posting(self):
        bill = {"id": "5", "provider": {"id": "546"}, "observations": MARKER}
        self._wire(lookups=[[bill]])

        result = self.client.bills.create_once(self._params(provider={"id": 546}), "doc-1")

        self.assertIs(bill, result)
        self.assertEqual([], self._params_of("post"))

    def test_precheck_can_be_skipped(self):
        self._wire(posts=[{"id": "7"}])

        self.client.bills.create_once(self._params(), "doc-1", precheck=False)

        self.assertEqual(["post"], [call[0] for call in self.calls])

    def test_definitive_error_is_raised_unchanged(self):
        error = alegrapy.AlegraValidationError("no", status_code=400)
        self._wire(posts=[error], lookups=[[], []])

        with self.assertRaises(alegrapy.AlegraValidationError) as ctx:
            self.client.bills.create_once(self._params(), "doc-1")

        self.assertIs(error, ctx.exception)
        self.assertEqual(1, len(self._params_of("post")))

    def test_ambiguous_failure_is_recovered_by_the_marker(self):
        bill = {"id": "5", "observations": MARKER}
        self._wire(posts=[alegrapy.AlegraTimeoutError("t")], lookups=[[bill]])

        result = self.client.bills.create_once(
            self._params(), "doc-1", precheck=False, with_outcome=True
        )

        self.assertEqual((bill, "recovered"), (result.record, result.outcome.value))

    def test_unverified_raise_never_posts_twice(self):
        self._wire(posts=[alegrapy.AlegraTimeoutError("t")], lookups=[[], []])

        with self.assertRaises(alegrapy.AlegraUnverifiedCreateError) as ctx:
            self.client.bills.create_once(
                self._params(), "doc-1", on_unverified="raise",
                verify_window=0, precheck=False,
            )

        self.assertEqual("doc-1", ctx.exception.dedup_key)
        self.assertEqual("546", str(ctx.exception.client_id))
        self.assertEqual("bills", ctx.exception.resource)
        self.assertEqual(1, len(self._params_of("post")))

    def test_unverified_retry_posts_at_most_twice(self):
        timeout = alegrapy.AlegraTimeoutError("t")
        self._wire(posts=[timeout, timeout], lookups=[[]] * 4)

        with patch.object(_CREATE_ONCE_TIME, "sleep"), \
                self.assertRaises(alegrapy.AlegraUnverifiedCreateError):
            self.client.bills.create_once(
                self._params(), "doc-1", verify_window=0, precheck=False
            )

        self.assertEqual(2, len(self._params_of("post")))

    def test_invalid_input_sends_nothing(self):
        self._wire()
        cases = (
            (self._params(), "bad key", {}),
            ({"date": "2026-12-01"}, "doc-1", {}),
            (self._params(provider={}), "doc-1", {}),
            (self._params(provider="1/../x"), "doc-1", {}),
            (self._params(date="01/12/2026"), "doc-1", {}),
            (self._params(observations="x" * 490), "doc-1", {}),
            (self._params(), "doc-1", {"on_unverified": "ignore"}),
            (self._params(), "doc-1", {"verify_window": -1}),
            (self._params(), "doc-1", {"lookup_pages": 0}),
            (self._params(), "doc-1", {"with_outcome": 1}),
            ("params", "doc-1", {}),
        )
        for params, key, options in cases:
            with self.subTest(params=params, key=key, options=options), \
                    self.assertRaises(ValueError):
                self.client.bills.create_once(params, key, **options)
        self.assertEqual([], self.calls)


if __name__ == "__main__":
    unittest.main()
