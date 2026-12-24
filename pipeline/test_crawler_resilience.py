"""부분 수집/backlog/publication 차단 회귀 테스트."""

import json
import os
import sys
import tempfile
import unittest
from datetime import date
from unittest import mock

import crawler_runner


class FakeDB:
    def __init__(self):
        self.upserted = []

    def upsert_raw(self, rows):
        self.upserted.extend(rows)
        return len(rows), 0, 0


def one_case(serial):
    return [{
        "serial": serial,
        "case_name": "테스트",
        "case_number": f"2026다{serial}",
        "date": "20260101",
        "court": "대법원",
    }]


def precedent_xml(total, page, *, item_count=None):
    if item_count is None:
        item_count = max(0, min(100, total - ((page - 1) * 100)))
    first_serial = ((page - 1) * 100) + 1
    items = "".join(
        "<prec>"
        f"<판례일련번호>{serial}</판례일련번호>"
        f"<사건명>x</사건명><사건번호>2026다{serial}</사건번호>"
        "<선고일자>20260101</선고일자><법원명>대법원</법원명>"
        "</prec>"
        for serial in range(first_serial, first_serial + item_count)
    )
    return f"<PrecSearch><totalCnt>{total}</totalCnt>{items}</PrecSearch>".encode()


class RangeFetchTests(unittest.TestCase):
    def test_later_page_failure_discards_the_whole_date(self):
        with (
            mock.patch.object(
                crawler_runner,
                "fetch_xml_safe",
                side_effect=[precedent_xml(150, 1), None],
            ),
            mock.patch.object(crawler_runner.time, "sleep"),
        ):
            with self.assertRaises(crawler_runner.RangeFetchError) as caught:
                crawler_runner.fetch_cases_for_range("20260101")

        self.assertEqual(caught.exception.page, 2)
        self.assertEqual(caught.exception.reason, "request_failed")

    def test_error_xml_is_never_a_normal_zero_for_either_endpoint(self):
        for fetch_call in (
            lambda: crawler_runner.fetch_cases_for_range("20260101"),
            lambda: crawler_runner._fetch_detc_page(1),
        ):
            with self.subTest(fetch_call=fetch_call):
                with mock.patch.object(
                    crawler_runner, "fetch_xml_safe", return_value=b"<error/>"
                ):
                    with self.assertRaises(crawler_runner.RangeFetchError) as caught:
                        fetch_call()
                self.assertEqual(caught.exception.reason, "unexpected_xml_root")

        with mock.patch.object(
            crawler_runner,
            "fetch_xml_safe",
            return_value=(
                b"<PrecSearch><totalCnt>0</totalCnt><error/></PrecSearch>"
            ),
        ):
            with self.assertRaises(crawler_runner.RangeFetchError) as caught:
                crawler_runner.fetch_cases_for_range("20260101")
        self.assertEqual(caught.exception.reason, "api_error_envelope")

    def test_expected_roots_still_require_explicit_total_count(self):
        responses = (
            (b"<PrecSearch/>", lambda: crawler_runner.fetch_cases_for_range("20260101")),
            (b"<DetcSearch/>", lambda: crawler_runner._fetch_detc_page(1)),
        )
        for response, fetch_call in responses:
            with self.subTest(response=response):
                with mock.patch.object(
                    crawler_runner, "fetch_xml_safe", return_value=response
                ):
                    with self.assertRaises(crawler_runner.RangeFetchError) as caught:
                        fetch_call()
                self.assertEqual(caught.exception.reason, "missing_total_count")

    def test_explicit_zero_is_valid_for_both_endpoints(self):
        with mock.patch.object(
            crawler_runner,
            "fetch_xml_safe",
            return_value=b"<PrecSearch><totalCnt>0</totalCnt></PrecSearch>",
        ):
            self.assertEqual(crawler_runner.fetch_cases_for_range("20260101"), [])
        with mock.patch.object(
            crawler_runner,
            "fetch_xml_safe",
            return_value=b"<DetcSearch><totalCnt>0</totalCnt></DetcSearch>",
        ):
            self.assertEqual(crawler_runner._fetch_detc_page(1), [])

    def test_implausible_precedent_total_is_bounded_before_page_two(self):
        total = (crawler_runner.PRECEDENT_MAX_PAGES_PER_RANGE + 1) * 100
        first_page = precedent_xml(total, 1)
        with mock.patch.object(
            crawler_runner, "fetch_xml_safe", return_value=first_page
        ) as fetch:
            with self.assertRaises(crawler_runner.RangeFetchError) as caught:
                crawler_runner.fetch_cases_for_range("20260101~20261231")

        self.assertEqual(caught.exception.reason, "configured_page_limit_exceeded")
        fetch.assert_called_once()

    def test_partial_schema_item_fails_the_whole_range_before_upsert(self):
        partial = (
            "<PrecSearch><totalCnt>1</totalCnt><prec>"
            "<판례일련번호>1</판례일련번호><사건명>x</사건명>"
            "<선고일자>20260101</선고일자><법원명>대법원</법원명>"
            "</prec></PrecSearch>"
        ).encode()
        db = FakeDB()
        with mock.patch.object(
            crawler_runner, "fetch_xml_safe", return_value=partial
        ):
            result = crawler_runner.crawl_scan_ranges(
                db,
                [("20260101", "20260101")],
                sleep_fn=lambda: None,
            )

        self.assertEqual(db.upserted, [])
        self.assertEqual(result["errors"], 1)
        self.assertEqual(result["failed"][0]["last_error"], "missing_case_number")

    def test_precedent_date_must_be_real_and_inside_requested_range(self):
        invalid = precedent_xml(1, 1).replace(b"20260101", b"20260230")
        with mock.patch.object(
            crawler_runner, "fetch_xml_safe", return_value=invalid
        ):
            with self.assertRaises(crawler_runner.RangeFetchError) as caught:
                crawler_runner.fetch_cases_for_range("20260201~20260228")
        self.assertEqual(caught.exception.reason, "invalid_case_date")

    def test_detc_partial_schema_is_rejected(self):
        partial = (
            "<DetcSearch><totalCnt>1</totalCnt><Detc>"
            "<헌재결정례일련번호>1</헌재결정례일련번호>"
            "<종국일자>20260101</종국일자>"
            "</Detc></DetcSearch>"
        ).encode()
        with mock.patch.object(
            crawler_runner, "fetch_xml_safe", return_value=partial
        ):
            with self.assertRaises(crawler_runner.RangeFetchError) as caught:
                crawler_runner._fetch_detc_page(1)
        self.assertEqual(caught.exception.reason, "missing_case_number")


class BacklogLifecycleTests(unittest.TestCase):
    def test_compact_checkpoint_roundtrips_full_bootstrap_state(self):
        items = [{"start": "20260101", "end": "20260101", "attempts": 2,
                  "failed_pages": [3], "last_error": "request_failed"}]
        with tempfile.TemporaryDirectory() as data_dir:
            crawler_runner.save_failed_dates(
                data_dir, items, mode=crawler_runner.BACKLOG_MODE_FULL_BOOTSTRAP
            )
            with open(os.path.join(data_dir, "failed_dates.json"), encoding="utf-8") as stream:
                raw = stream.read()
            backlog, mode = crawler_runner.load_failed_dates_state(data_dir)
        self.assertNotIn("\n", raw)
        self.assertEqual(backlog, items)
        self.assertEqual(mode, crawler_runner.BACKLOG_MODE_FULL_BOOTSTRAP)

    def test_failed_checkpoint_replace_keeps_previous_authoritative_state(self):
        old = [{"start": "20260101", "end": "20260101", "attempts": 1,
                "failed_pages": [2], "last_error": "request_failed"}]
        new = [{**old[0], "attempts": 2, "failed_pages": [3]}]
        with tempfile.TemporaryDirectory() as data_dir:
            crawler_runner.save_failed_dates(data_dir, old)
            path = os.path.join(data_dir, "failed_dates.json")
            with open(path, "rb") as stream:
                before = stream.read()
            with mock.patch.object(crawler_runner.os, "replace", side_effect=OSError("injected")):
                with self.assertRaises(OSError):
                    crawler_runner.save_failed_dates(data_dir, new)
            with open(path, "rb") as stream:
                self.assertEqual(stream.read(), before)
            backlog, _mode = crawler_runner.load_failed_dates_state(data_dir)
            self.assertEqual(backlog, old)

    def test_full_bootstrap_resume_uses_only_authoritative_pending_work(self):
        prior = [
            {
                "start": "20200101",
                "end": "20201231",
                "attempts": 1,
                "failed_pages": [2],
                "last_error": "request_failed",
            },
            {
                "kind": "detc",
                "page": 7,
                "attempts": 1,
                "last_error": "request_failed",
            },
        ]
        ranges, pages, journal = crawler_runner.prepare_full_bootstrap_work(
            date(2026, 7, 20),
            prior,
            crawler_runner.BACKLOG_MODE_FULL_BOOTSTRAP,
        )

        self.assertEqual(ranges, [("20200101", "20201231")])
        self.assertEqual(pages, [7])
        self.assertEqual(journal, prior)

    def test_new_full_bootstrap_prejournals_every_source(self):
        with (
            mock.patch.object(
                crawler_runner,
                "get_full_bootstrap_ranges",
                return_value=[("19480815", "19481231"), ("19490101", "19491231")],
            ),
            mock.patch.object(crawler_runner, "DETC_MAX_PAGES", 2),
        ):
            ranges, pages, journal = crawler_runner.prepare_full_bootstrap_work(
                date(2026, 7, 20), [], None
            )

        self.assertEqual(len(journal), 4)
        self.assertEqual(ranges, [
            ("19480815", "19481231"),
            ("19490101", "19491231"),
        ])
        self.assertEqual(pages, [1, 2])

    def test_empty_full_bootstrap_marker_survives_until_final_validation(self):
        with tempfile.TemporaryDirectory() as data_dir:
            crawler_runner.save_failed_dates(
                data_dir,
                [],
                mode=crawler_runner.BACKLOG_MODE_FULL_BOOTSTRAP,
                retain_empty=True,
            )
            backlog, mode = crawler_runner.load_failed_dates_state(data_dir)
            self.assertEqual(backlog, [])
            self.assertEqual(mode, crawler_runner.BACKLOG_MODE_FULL_BOOTSTRAP)

            crawler_runner.save_failed_dates(
                data_dir,
                [],
                mode=mode,
                retain_empty=False,
            )
            self.assertFalse(
                os.path.exists(os.path.join(data_dir, "failed_dates.json"))
            )

    def test_empty_bootstrap_marker_reseeds_when_completed_baseline_is_invalid(self):
        with tempfile.TemporaryDirectory() as data_dir:
            db_path = os.path.join(data_dir, "master.db")
            db = crawler_runner.MasterDB(db_path)
            db.conn.executemany(
                "INSERT INTO cases "
                "(serial, case_name, case_number, case_number_clean, date, court) "
                "VALUES (?, 'x', ?, ?, ?, '대법원')",
                [
                    ("1", "1950다1", "1950다1", "19500101"),
                    ("2", "2025다2", "2025다2", "20250101"),
                ],
            )
            db.conn.commit()
            db.close()
            crawler_runner.save_failed_dates(
                data_dir,
                [],
                mode=crawler_runner.BACKLOG_MODE_FULL_BOOTSTRAP,
                retain_empty=True,
            )
            backlog, mode = crawler_runner.load_failed_dates_state(data_dir)

            with mock.patch.object(
                crawler_runner, "BASELINE_MIN_PRECEDENTS", 2
            ):
                resolved_mode = crawler_runner.resolve_full_bootstrap_resume_mode(
                    db_path, date(2026, 7, 20), backlog, mode
                )
            self.assertIsNone(resolved_mode)

            with (
                mock.patch.object(
                    crawler_runner,
                    "get_full_bootstrap_ranges",
                    return_value=[("19480815", "20260720")],
                ),
                mock.patch.object(crawler_runner, "DETC_MAX_PAGES", 2),
            ):
                ranges, pages, journal = crawler_runner.prepare_full_bootstrap_work(
                    date(2026, 7, 20), backlog, resolved_mode
                )

        self.assertEqual(ranges, [("19480815", "20260720")])
        self.assertEqual(pages, [1, 2])
        self.assertEqual(len(journal), 3)

    def test_first_request_hard_stop_has_already_journaled_all_ranges(self):
        dates = [
            ("20260101", "20260101"),
            ("20260102", "20260102"),
        ]
        snapshots = []

        def persist(items):
            snapshots.append([dict(item) for item in items])

        def terminate(_date_range):
            raise SystemExit(143)

        with self.assertRaises(SystemExit):
            crawler_runner.crawl_scan_ranges(
                FakeDB(),
                dates,
                fetcher=terminate,
                sleep_fn=lambda: None,
                persist_backlog=persist,
            )

        self.assertEqual(
            [(item["start"], item["end"]) for item in snapshots[0]], dates
        )
        self.assertTrue(
            all(item["attempts"] == 0 for item in snapshots[0])
        )

    def test_new_failure_is_atomic_before_an_abrupt_interruption(self):
        with tempfile.TemporaryDirectory() as data_dir:
            def persist(items):
                crawler_runner.save_failed_dates(data_dir, items)
                if any(
                    item.get("last_error") == "request_failed" for item in items
                ):
                    raise SystemExit(143)

            def fail(date_range):
                raise crawler_runner.RangeFetchError(
                    date_range, 2, "request_failed"
                )

            with self.assertRaises(SystemExit):
                crawler_runner.crawl_scan_ranges(
                    FakeDB(),
                    [("20260101", "20260101")],
                    fetcher=fail,
                    sleep_fn=lambda: None,
                    persist_backlog=persist,
                )

            reloaded = crawler_runner.load_failed_dates(data_dir)

        self.assertEqual(reloaded[0]["failed_pages"], [2])
        self.assertEqual(reloaded[0]["attempts"], 1)

    def test_one_of_three_failed_dates_is_retried_then_removed(self):
        dates = [
            ("20260101", "20260101"),
            ("20260102", "20260102"),
            ("20260103", "20260103"),
        ]

        def first_fetch(date_range):
            if date_range == "20260102":
                raise crawler_runner.RangeFetchError(
                    date_range, 2, "request_failed"
                )
            return one_case(date_range[-2:])

        first_db = FakeDB()
        result = crawler_runner.crawl_scan_ranges(
            first_db, dates, fetcher=first_fetch, sleep_fn=lambda: None
        )
        self.assertEqual(
            [(item["start"], item["end"]) for item in result["failed"]],
            [("20260102", "20260102")],
        )
        self.assertFalse(crawler_runner.publication_allowed(result["failed"]))
        self.assertEqual(len(first_db.upserted), 2)

        with tempfile.TemporaryDirectory() as data_dir:
            crawler_runner.save_failed_dates(data_dir, result["failed"])
            reloaded = crawler_runner.load_failed_dates(data_dir)
            merged = crawler_runner.merge_scan_ranges(
                [("20260103", "20260103")], reloaded
            )
            self.assertEqual(merged, [
                ("20260102", "20260102"),
                ("20260103", "20260103"),
            ])

            retry = crawler_runner.crawl_scan_ranges(
                FakeDB(),
                merged,
                prior_backlog=reloaded,
                fetcher=lambda date_range: one_case(date_range[-2:]),
                sleep_fn=lambda: None,
            )
            self.assertEqual(retry["failed"], [])
            crawler_runner.save_failed_dates(data_dir, retry["failed"])
            self.assertFalse(
                os.path.exists(os.path.join(data_dir, "failed_dates.json"))
            )

    def test_legacy_list_state_migrates_without_loss(self):
        with tempfile.TemporaryDirectory() as data_dir:
            path = os.path.join(data_dir, "failed_dates.json")
            with open(path, "w", encoding="utf-8") as stream:
                json.dump([{"start": "20250101", "end": "20250101"}], stream)

            backlog = crawler_runner.load_failed_dates(data_dir)

        self.assertEqual(backlog, [{
            "start": "20250101",
            "end": "20250101",
            "attempts": 0,
            "failed_pages": [],
            "last_error": "legacy_state",
        }])

    def test_corrupt_state_fails_closed_and_is_not_deleted(self):
        with tempfile.TemporaryDirectory() as data_dir:
            path = os.path.join(data_dir, "failed_dates.json")
            original = b'{"schema":2,"backlog":['
            with open(path, "wb") as stream:
                stream.write(original)

            with self.assertRaises(crawler_runner.BacklogStateError):
                crawler_runner.load_failed_dates(data_dir)

            with open(path, "rb") as stream:
                self.assertEqual(stream.read(), original)


class DetcBacklogTests(unittest.TestCase):
    def test_failed_page_is_durable_and_retried_before_schedule(self):
        prior = [{
            "kind": "detc",
            "page": 42,
            "attempts": 1,
            "last_error": "request_failed",
        }]
        pages = crawler_runner.merge_detc_pages([1], prior)
        self.assertEqual(pages, [42, 1])

        def first_fetch(page):
            if page == 42:
                raise crawler_runner.RangeFetchError("detc", page, "request_failed")
            return one_case(f"D{page}")

        first = crawler_runner.crawl_detc_scan(
            FakeDB(),
            pages,
            prior_backlog=prior,
            fetcher=first_fetch,
            sleep_fn=lambda: None,
        )
        self.assertEqual(
            [item["page"] for item in first["failed"] if item.get("kind") == "detc"],
            [42],
        )
        self.assertFalse(crawler_runner.publication_allowed(first["failed"]))

        retry = crawler_runner.crawl_detc_scan(
            FakeDB(),
            crawler_runner.merge_detc_pages([], first["failed"]),
            prior_backlog=first["failed"],
            fetcher=lambda page: one_case(f"D{page}"),
            sleep_fn=lambda: None,
        )
        self.assertEqual(retry["failed"], [])

    def test_first_request_hard_stop_journals_all_detc_pages(self):
        snapshots = []

        def terminate(_page):
            raise SystemExit(143)

        with self.assertRaises(SystemExit):
            crawler_runner.crawl_detc_scan(
                FakeDB(),
                [7, 8],
                fetcher=terminate,
                sleep_fn=lambda: None,
                persist_backlog=lambda items: snapshots.append(items),
            )

        self.assertEqual([item["page"] for item in snapshots[0]], [7, 8])
        self.assertTrue(all(item["attempts"] == 0 for item in snapshots[0]))


class PublicationGateTests(unittest.TestCase):
    def test_only_incremental_retrieval_failures_can_publish_without_breaker(self):
        failed = [{"last_error": "request_failed"}, {"kind": "detc", "last_error": "request_failed"}]
        self.assertFalse(crawler_runner.publication_allowed(failed))
        self.assertTrue(crawler_runner.publication_allowed(failed, incremental=True))
        self.assertFalse(crawler_runner.publication_allowed(failed, incremental=True, circuit_broken=True))
        # Systemic, unknown or never-attempted work never publishes around itself.
        for reason in ("unexpected_xml_root", "api_error_envelope", "internal_error",
                       "range_fetch_error", "reference_record_removed_or_changed",
                       "scheduled_not_attempted", "circuit_breaker_not_attempted",
                       "initial_detc_scan_not_attempted", "legacy_state", "OC=private"):
            with self.subTest(reason=reason):
                self.assertFalse(crawler_runner.publication_allowed(
                    [*failed, {"last_error": reason}], incremental=True))
        # A precedent range is written atomically, so a row-level rejection or a
        # response-level failure keeps its archived rows and can wait in the backlog.
        for reason in ("missing_case_number", "missing_total_count", "known_error_review_required",
                       "merged_case_members_removed", "quarantined_raw_changed_requires_review"):
            with self.subTest(reason=reason):
                self.assertTrue(crawler_runner.publication_allowed(
                    [*failed, {"last_error": reason}], incremental=True))
                self.assertFalse(crawler_runner.publication_allowed(
                    [*failed, {"last_error": reason}]))
                self.assertFalse(crawler_runner.publication_allowed(
                    [*failed, {"kind": "detc", "last_error": reason}], incremental=True))

    def test_many_isolated_rejections_look_systemic_and_block(self):
        cap = crawler_runner.MAX_ISOLATED_PRECEDENT_FAILURES
        held = [{"last_error": "quarantined_raw_changed_requires_review"}] * cap
        retrieval = [{"last_error": "request_failed"}] * (cap * 2)
        self.assertTrue(crawler_runner.publication_allowed(held + retrieval, incremental=True))
        self.assertFalse(crawler_runner.publication_allowed(
            held + [{"last_error": "source_case_number_changed"}], incremental=True))

    def test_row_level_rejections_do_not_trip_the_circuit_breaker(self):
        db = mock.Mock()
        db.upsert_raw.return_value = (1, 0, 0)
        ranges = [(f"2026{m:02d}01", f"2026{m:02d}28") for m in range(1, 13)]
        held = set(r[0] for r in ranges[:10])

        def fetch(value, replay=None):
            if value.split("~")[0] in held:
                raise crawler_runner.RangeFetchError(value, 1, "quarantined_raw_changed_requires_review")
            return one_case("9")

        with mock.patch.object(crawler_runner, "CIRCUIT_BREAKER_THRESHOLD", 3):
            result = crawler_runner.crawl_scan_ranges(db, ranges, fetcher=fetch, sleep_fn=lambda: None)
        self.assertFalse(result["circuit_broken"])
        self.assertEqual(db.upsert_raw.call_count, 2)
        self.assertEqual(len(result["failed"]), 10)

        def outage(value, replay=None):
            raise crawler_runner.RangeFetchError(value, 1, "request_failed")

        with mock.patch.object(crawler_runner, "CIRCUIT_BREAKER_THRESHOLD", 3):
            result = crawler_runner.crawl_scan_ranges(mock.Mock(), ranges, fetcher=outage, sleep_fn=lambda: None)
        self.assertTrue(result["circuit_broken"])

    def _run_partial_crawl(self, *, blocked=False, reason="request_failed", full_bootstrap=False,
                           mode=crawler_runner.BACKLOG_MODE_INCREMENTAL, circuit=False, invalid_baseline=False):
        with tempfile.TemporaryDirectory() as data_dir:
            path = os.path.join(data_dir, "master.db")
            db = crawler_runner.MasterDB(path)
            db.upsert_raw([
                dict(serial="1", case_name="historical", case_number="1950다1", date="19500101", court="대법원"),
                dict(serial="2", case_name="retained failed range", case_number="2026다2", date="20260102", court="대법원"),
                dict(serial="3", case_name="recent", case_number="2026다3", date="20260719", court="대법원"),
                dict(serial="D1", case_name="retained failed page", case_number="2026헌마1", date="20260719", court="헌법재판소"),
            ])
            held = db.conn.execute("SELECT * FROM cases WHERE serial IN ('2','D1') ORDER BY serial").fetchall()
            db.close()

            def fetch_range(value, replay=None):
                if value == "20260102":
                    raise crawler_runner.RangeFetchError(value, 1, reason)
                return one_case("4")

            def fetch_detc(page, replay=None):
                raise crawler_runner.RangeFetchError("detc", page, "request_failed")

            baseline = crawler_runner.require_healthy_baseline
            with (
                mock.patch.object(crawler_runner, "BASELINE_MIN_PRECEDENTS", 3),
                mock.patch.object(crawler_runner, "MIN_PUBLIC_CORE_KEYS", 1),
                mock.patch.object(crawler_runner, "CIRCUIT_BREAKER_THRESHOLD", 1 if circuit else 5),
                mock.patch.object(crawler_runner, "fetch_cases_for_range", side_effect=fetch_range),
                mock.patch.object(crawler_runner, "_fetch_detc_page", side_effect=fetch_detc),
                mock.patch.object(crawler_runner.time, "sleep"),
                mock.patch.object(crawler_runner, "send_pipeline_alert"),
                # Atomic checkpoint replacement has dedicated lifecycle tests.
                # Capture each checkpoint here and roundtrip its final state once.
                mock.patch.object(crawler_runner, "save_failed_dates") as checkpoints,
                mock.patch.object(crawler_runner, "require_healthy_baseline", wraps=baseline,
                                  **({"side_effect": crawler_runner.BaselineStateError("insufficient_precedent_count")}
                                     if invalid_baseline else {})),
            ):
                args = dict(master_db_path=path, data_dir=data_dir, today=date(2026, 7, 20),
                            scan_ranges=[("20260101", "20260101"), ("20260102", "20260102")],
                            detc_pages=[1], prior_backlog=[], full_bootstrap=full_bootstrap, backlog_mode=mode)
                if blocked:
                    with self.assertRaises(SystemExit) as caught:
                        crawler_runner.execute_local_crawl(**args)
                    self.assertEqual(caught.exception.code, 1)
                    self.assertFalse(os.path.exists(os.path.join(data_dir, "db.json")))
                else:
                    result = crawler_runner.execute_local_crawl(**args)
                    self.assertEqual((result["precedent_failed"], result["detc_failed"], result["failed_count"]), (1, 1, 2))
                    self.assertEqual(result["total_ins"], 1)
                    self.assertEqual(result["errors"], 2)
                    self.assertFalse(result["circuit_broken"])
                    with open(os.path.join(data_dir, "db.json"), encoding="utf-8") as stream:
                        cases = json.load(stream)["cases"]
                    self.assertIn("26Da4", cases)
                    self.assertEqual(cases["26Da2"][0][3], "retained failed range")
                    self.assertEqual(cases["26HM1"][0][3], "retained failed page")
            final_checkpoint = checkpoints.call_args
            crawler_runner.save_failed_dates(*final_checkpoint.args, **final_checkpoint.kwargs)
            backlog, saved_mode = crawler_runner.load_failed_dates_state(data_dir)
            self.assertEqual(saved_mode, mode)
            self.assertEqual(len(backlog), 2)
            self.assertEqual({item["last_error"] for item in backlog}, {reason, "request_failed"})
            self.assertTrue(all(item["attempts"] == 1 for item in backlog))
            db = crawler_runner.MasterDB(path)
            try:
                self.assertEqual(db.conn.execute("SELECT * FROM cases WHERE serial IN ('2','D1') ORDER BY serial").fetchall(), held)
            finally:
                db.close()

    def test_healthy_incremental_exports_successful_ranges_and_retains_failed_work(self):
        for reason in ("request_failed", "missing_tax_case_court", "known_error_source_unavailable",
                       "source_case_number_changed", "invalid_case_number",
                       "known_error_input_changed", "conflicting_case_court",
                       "missing_case_number", "missing_case_court", "merged_case_members_removed"):
            with self.subTest(reason=reason):
                self._run_partial_crawl(reason=reason)

    def test_partial_bootstrap_integrity_breaker_and_invalid_baseline_still_block(self):
        for options in (
                {"full_bootstrap": True},
                {"mode": crawler_runner.BACKLOG_MODE_FULL_BOOTSTRAP},
                {"reason": "unexpected_xml_root"},
                {"reason": "internal_error"},
                {"circuit": True},
                {"invalid_baseline": True}):
            with self.subTest(options=options):
                self._run_partial_crawl(blocked=True, **options)

    def test_integrity_reasons_remain_classified_without_exposing_unknown_text(self):
        for reason in ("quarantined_raw_changed_requires_review", "merged_case_members_removed",
                       "known_error_unreviewed_metadata", "metadata_migration_inventory_mismatch",
                       "unsupported_publication_serial", "unreviewed_unexportable_case"):
            self.assertEqual(crawler_runner._safe_failure_reason(ValueError(reason)), reason)
        self.assertEqual(crawler_runner._safe_failure_reason(ValueError("OC=private-token")), "internal_error")

    def test_empty_baseline_requires_explicit_full_bootstrap(self):
        with tempfile.TemporaryDirectory() as data_dir:
            empty_path = os.path.join(data_dir, "master.db")
            open(empty_path, "wb").close()
            with self.assertRaises(crawler_runner.BaselineStateError):
                crawler_runner.require_healthy_baseline(
                    empty_path, date(2026, 7, 20)
                )

        ranges = crawler_runner.get_full_bootstrap_ranges(date(2026, 7, 20))
        self.assertEqual(ranges[0][0], "19480815")
        self.assertEqual(ranges[-1][1], "20260720")

    def test_structurally_valid_but_truncated_baseline_is_rejected(self):
        with tempfile.TemporaryDirectory() as data_dir:
            path = os.path.join(data_dir, "master.db")
            db = crawler_runner.MasterDB(path)
            db.conn.executemany(
                "INSERT INTO cases "
                "(serial, case_name, case_number, case_number_clean, date, court) "
                "VALUES (?, 'x', ?, ?, ?, '대법원')",
                [
                    ("1", "1950다1", "1950다1", "19500101"),
                    ("2", "2025다2", "2025다2", "20250101"),
                    ("D1", "2025헌1", "2025헌1", "20250101"),
                ],
            )
            db.conn.commit()
            db.close()

            with self.assertRaises(crawler_runner.BaselineStateError) as caught:
                crawler_runner.require_healthy_baseline(
                    path, date(2026, 7, 20), require_detc=True
                )
            self.assertEqual(
                str(caught.exception), "insufficient_precedent_count"
            )

            with mock.patch.object(
                crawler_runner, "BASELINE_MIN_PRECEDENTS", 2
            ):
                stats = crawler_runner.require_healthy_baseline(
                    path, date(2026, 7, 20), require_detc=True
                )
            self.assertEqual(stats["precedent_count"], 2)
            self.assertEqual(stats["detc_count"], 1)

    def test_export_rejects_core_below_client_minimum(self):
        db = mock.Mock()
        db.export_core.return_value = ({"2026다1": [[1, 1, 1, "x"]]}, 0)
        db.court_resolver.code_map = {"대법원": 1}
        with tempfile.TemporaryDirectory() as data_dir:
            with mock.patch.object(crawler_runner, "MIN_PUBLIC_CORE_KEYS", 2):
                with self.assertRaises(crawler_runner.PublicationStateError):
                    crawler_runner.export_split_db(db, data_dir)
            self.assertFalse(os.path.exists(os.path.join(data_dir, "db.json")))

    def test_pipeline_report_contains_only_classified_fields(self):
        with tempfile.TemporaryDirectory() as data_dir:
            path = crawler_runner.write_pipeline_report(
                data_dir,
                status="success",
                reason="incremental_backlog",
                db_total=123,
                precedent_failed=2,
                detc_failed=1,
                circuit_broken=True,
            )
            with open(path, encoding="utf-8") as stream:
                payload = json.load(stream)

        self.assertEqual(payload["schema"], 1)
        self.assertEqual(payload["status"], "success")
        self.assertEqual(payload["reason"], "incremental_backlog")
        self.assertEqual((payload["precedent_failed"], payload["detc_failed"]), (2, 1))
        self.assertEqual(set(payload), {
            "schema",
            "generated_at",
            "status",
            "reason",
            "db_total",
            "precedent_failed",
            "detc_failed",
            "circuit_broken",
        })

    def test_pipeline_report_does_not_serialize_unknown_error_text(self):
        with tempfile.TemporaryDirectory() as data_dir:
            path = crawler_runner.write_pipeline_report(
                data_dir,
                status="blocked",
                reason="OC=super-secret-key",
            )
            with open(path, encoding="utf-8") as stream:
                raw = stream.read()
                payload = json.loads(raw)
        self.assertNotIn("super-secret-key", raw)
        self.assertEqual(payload["reason"], "internal_failure")

    def test_local_manifest_is_built_without_r2_credentials(self):
        with tempfile.TemporaryDirectory() as data_dir:
            db_path = os.path.join(data_dir, "db.json")
            with open(db_path, "w", encoding="utf-8") as stream:
                json.dump({
                    "version": "20260720",
                    "total": 1,
                    "keys": 1,
                    "cases": {"26다1": [[1, 1, 1, "x"]]},
                    "court_code_map": {"대법원": 1},
                }, stream, ensure_ascii=False)

            with mock.patch.dict(os.environ, {}, clear=True):
                manifest_path = crawler_runner.write_local_manifest(
                    data_dir, min_core_keys=1
                )

            with open(manifest_path, encoding="utf-8") as stream:
                manifest = json.load(stream)
        self.assertEqual(manifest["core"]["total"], 1)

    def test_gzip_output_is_deterministic_for_content_addressing(self):
        payload = {"version": "20260720", "cases": {"26Da1": [[1, 1, 1, "x"]]}}
        with tempfile.TemporaryDirectory() as data_dir:
            first = os.path.join(data_dir, "first.json")
            second = os.path.join(data_dir, "second.json")
            crawler_runner._write_gzipped_json(payload, first)
            crawler_runner._write_gzipped_json(payload, second)
            with open(first + ".gz", "rb") as stream:
                first_bytes = stream.read()
            with open(second + ".gz", "rb") as stream:
                second_bytes = stream.read()

        self.assertEqual(first_bytes, second_bytes)
        self.assertEqual(first_bytes[4:8], b"\x00\x00\x00\x00")

    def test_master_db_closes_on_unexpected_crawl_exception(self):
        fake_db = mock.Mock()
        fake_db.count.return_value = crawler_runner.BASELINE_MIN_PRECEDENTS
        fake_db.conn.execute.return_value.fetchone.return_value = (1,)
        with (
            tempfile.TemporaryDirectory() as data_dir,
            mock.patch.object(crawler_runner, "MasterDB", return_value=fake_db),
            mock.patch.object(crawler_runner, "save_failed_dates"),
            mock.patch.object(
                crawler_runner,
                "crawl_scan_ranges",
                side_effect=RuntimeError("classified test failure"),
            ),
        ):
            with self.assertRaises(RuntimeError):
                crawler_runner.execute_local_crawl(
                    master_db_path=os.path.join(data_dir, "master.db"),
                    data_dir=data_dir,
                    today=date(2026, 7, 20),
                    scan_ranges=[("20260101", "20260101")],
                    detc_pages=[1],
                    prior_backlog=[],
                    full_bootstrap=False,
                )
        fake_db.close.assert_called_once_with()


class TargetedRefreshTests(unittest.TestCase):
    def test_refresh_dates_are_strict_bounded_and_preserve_first_occurrence(self):
        today = date(2026, 7, 20)
        self.assertEqual(crawler_runner.parse_refresh_dates("", today), [])
        self.assertEqual(crawler_runner.parse_refresh_dates("20150910,20190624,20150910,19480815,20260720", today),
                         [(v, v) for v in ("20150910", "20190624", "19480815", "20260720")])
        maximum = [f"202601{day:02d}" for day in range(1, 32)] + ["20260201"]
        self.assertEqual(crawler_runner.parse_refresh_dates(",".join(maximum), today), [(v, v) for v in maximum])
        messages = set()
        for value in ("2015-09-10", "2015091", "201509100", "20150910,", ",20150910", "20150910,,20190624",
                      " 20150910", "20150910, 20190624", "20260230", "19480814", "20260721", "abcdefgh", "２０１５０９１０", ",".join(["20150910"] * 33),
                      ",".join(f"202601{day:02d}" for day in range(1, 32)) + ",20260201,20260202"):
            with self.subTest(value=value), self.assertRaises(ValueError) as caught:
                crawler_runner.parse_refresh_dates(value, today)
            messages.add(str(caught.exception))
        self.assertEqual(len(messages), 1)
        self.assertEqual(messages, {"invalid_refresh_dates"})

    def test_refresh_plan_selects_only_requested_dates_without_network_or_storage(self):
        with (
            tempfile.TemporaryDirectory() as folder,
            mock.patch.object(sys, "argv", ["crawler_runner.py", "--plan", "--refresh-dates", "20150910,20190624",
                                            "--data-dir", folder]),
            mock.patch.object(crawler_runner, "get_today_scan_ranges") as regular,
            mock.patch.object(crawler_runner, "get_detc_pages_for_today") as detc,
            mock.patch.object(crawler_runner, "fetch_recent_ruling_dates") as recent,
            mock.patch.object(crawler_runner, "execute_local_crawl") as execute,
            mock.patch.object(crawler_runner, "scan_plan_summary", wraps=crawler_runner.scan_plan_summary) as summary,
        ):
            crawler_runner.main()
            self.assertEqual(summary.call_args.args[0], [("20150910", "20150910"), ("20190624", "20190624")])
            regular.assert_not_called()
            detc.assert_not_called()
            recent.assert_not_called()
            execute.assert_not_called()
            self.assertEqual(os.listdir(folder), [])

    def test_refresh_conflicts_are_rejected_before_fetch_or_execution(self):
        for option in ("--full-bootstrap", "--verify-reviewed-ranges"):
            with (
                self.subTest(option=option),
                mock.patch.object(sys, "argv", ["crawler_runner.py", "--plan", "--refresh-dates", "20150910", option]),
                mock.patch.object(crawler_runner, "execute_local_crawl") as execute,
                mock.patch.object(crawler_runner, "fetch_recent_ruling_dates") as recent,
                mock.patch.object(sys, "stderr"),
                self.assertRaises(SystemExit) as caught,
            ):
                crawler_runner.main()
            self.assertEqual(caught.exception.code, 2)
            execute.assert_not_called()
            recent.assert_not_called()

    def test_refresh_rejects_persisted_full_bootstrap_work(self):
        with tempfile.TemporaryDirectory() as folder:
            crawler_runner.save_failed_dates(folder, [], mode=crawler_runner.BACKLOG_MODE_FULL_BOOTSTRAP, retain_empty=True)
            with (
                mock.patch.object(sys, "argv", ["crawler_runner.py", "--refresh-dates", "20150910", "--data-dir", folder]),
                mock.patch.dict(os.environ, {"BUPGOGAE_API_KEY": "test-only-key"}, clear=True),
                mock.patch.object(crawler_runner, "require_healthy_baseline"),
                mock.patch.object(crawler_runner, "fetch_recent_ruling_dates") as recent,
                mock.patch.object(crawler_runner, "execute_local_crawl") as execute,
                mock.patch.object(sys, "stderr"),
                self.assertRaises(SystemExit),
            ):
                crawler_runner.main()
            recent.assert_not_called()
            execute.assert_not_called()
            self.assertEqual(crawler_runner.load_failed_dates_state(folder),
                             ([], crawler_runner.BACKLOG_MODE_FULL_BOOTSTRAP))

    def test_targeted_startup_rejects_baseline_without_constitutional_records(self):
        class FixedDate(date):
            @classmethod
            def today(cls):
                return date(2026, 11, 5)

        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "master.db")
            db = crawler_runner.MasterDB(path)
            db.upsert_raw([
                dict(serial="1", case_name="historical", case_number="1950다1", date="19500101", court="대법원"),
                dict(serial="2", case_name="recent", case_number="2026다2", date="20261101", court="대법원"),
            ])
            db.close()
            with (
                mock.patch.object(sys, "argv", ["crawler_runner.py", "--refresh-dates", "20150910", "--data-dir", folder]),
                mock.patch.dict(os.environ, {"BUPGOGAE_API_KEY": "test-only-key"}, clear=True),
                mock.patch.object(crawler_runner, "date", FixedDate),
                mock.patch.object(crawler_runner, "BASELINE_MIN_PRECEDENTS", 2),
                mock.patch.object(crawler_runner, "fetch_cases_for_range") as fetch,
                mock.patch.object(crawler_runner, "fetch_recent_ruling_dates") as recent,
                mock.patch.object(crawler_runner, "execute_local_crawl") as execute,
                mock.patch.object(crawler_runner, "send_pipeline_alert"),
            ):
                # The precedent baseline itself is healthy; only DETC is missing.
                crawler_runner.require_healthy_baseline(path, date(2026, 11, 5))
                with self.assertRaises(SystemExit) as caught:
                    crawler_runner.main()
                self.assertEqual(caught.exception.code, 1)
                fetch.assert_not_called()
                recent.assert_not_called()
                execute.assert_not_called()
            self.assertFalse(os.path.exists(os.path.join(folder, "db.json")))

    def test_targeted_cli_updates_real_export_and_retries_only_prior_work_without_r2(self):
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "master.db")
            db = crawler_runner.MasterDB(path)
            db.upsert_raw([
                dict(serial="1", case_name="historical", case_number="1950다1", date="19500101", court="대법원"),
                dict(serial="2", case_name="recent", case_number="2026다2", date="20260719", court="대법원"),
                dict(serial="D1", case_name="constitutional", case_number="2026헌마1", date="20260719", court="헌법재판소"),
                dict(serial="10", case_name="old title", case_number="2015나10", date="20150910", court="광주고등법원"),
            ])
            db.close()
            crawler_runner.save_failed_dates(folder, [{"start": "20260102", "end": "20260102", "attempts": 1,
                                                       "failed_pages": [1], "last_error": "request_failed"},
                                                      {"kind": "detc", "page": 7, "attempts": 1,
                                                       "last_error": "request_failed"}])

            def fetch_range(value, replay=None):
                if value == "20150910":
                    return [dict(serial="10", case_name="current title", case_number="2015나10",
                                 date="20150910", court="광주고등법원(전주)")]
                return []

            write_manifest = crawler_runner.write_local_manifest
            save_checkpoint = crawler_runner.save_failed_dates

            class FixedDate(date):
                @classmethod
                def today(cls):
                    return date(2026, 7, 20)

            with (
                mock.patch.object(sys, "argv", ["crawler_runner.py", "--refresh-dates", "20150910,20190624", "--data-dir", folder]),
                mock.patch.dict(os.environ, {"BUPGOGAE_API_KEY": "test-only-key"}, clear=True),
                mock.patch.object(crawler_runner, "date", FixedDate),
                mock.patch.object(crawler_runner, "save_failed_dates") as checkpoints,
                mock.patch.object(crawler_runner, "BASELINE_MIN_PRECEDENTS", 3),
                mock.patch.object(crawler_runner, "MIN_PUBLIC_CORE_KEYS", 1),
                mock.patch.object(crawler_runner, "get_today_scan_ranges") as regular,
                mock.patch.object(crawler_runner, "get_detc_pages_for_today") as scheduled_detc,
                mock.patch.object(crawler_runner, "fetch_recent_ruling_dates") as recent,
                mock.patch.object(crawler_runner, "fetch_cases_for_range", side_effect=fetch_range) as fetch,
                mock.patch.object(crawler_runner, "_fetch_detc_page", return_value=[]) as fetch_detc,
                mock.patch.object(crawler_runner.time, "sleep"),
                mock.patch.object(crawler_runner, "send_telegram_report"),
                mock.patch.object(crawler_runner, "write_local_manifest",
                                  side_effect=lambda data_dir: write_manifest(data_dir, min_core_keys=1)),
            ):
                crawler_runner.main()
                self.assertEqual({call.args[0] for call in fetch.call_args_list}, {"20150910", "20190624", "20260102"})
                self.assertEqual(fetch.call_count, 3)
                regular.assert_not_called()
                scheduled_detc.assert_not_called()
                recent.assert_not_called()
                self.assertEqual([call.args[0] for call in fetch_detc.call_args_list], [7])
            final_checkpoint = checkpoints.call_args
            save_checkpoint(*final_checkpoint.args, **final_checkpoint.kwargs)
            with open(os.path.join(folder, "db.json"), encoding="utf-8") as stream:
                payload = json.load(stream)
            self.assertEqual(payload["cases"]["15Na10"],
                             [[10, payload["court_code_map"]["광주고등법원(전주)"], 150910, "current title"]])
            self.assertTrue(os.path.exists(os.path.join(folder, "manifest.json")))
            self.assertEqual(crawler_runner.load_failed_dates(folder), [])


class ReviewedIncidentScheduleTests(unittest.TestCase):
    def test_incident_windows_are_additive_and_their_failures_still_block_publication(self):
        scheduled = [("20261024", "20261024"), ("20130701", "20130731")]
        ranges = crawler_runner.include_reviewed_failure_ranges(scheduled)
        self.assertTrue(set(scheduled) <= set(ranges))
        self.assertTrue(set(crawler_runner.REVIEWED_FAILURE_RANGES) <= set(ranges))
        self.assertEqual(len(ranges), len(set(ranges)))
        calls = []
        def fetch(dates):
            calls.append(dates)
            if dates == "20240901~20240930":
                raise crawler_runner.RangeFetchError(dates, 1, "known_error_review_required")
            return one_case(str(len(calls)))
        result = crawler_runner.crawl_scan_ranges(FakeDB(), ranges, fetcher=fetch, sleep_fn=lambda: None)
        self.assertIn("20261024", calls)
        self.assertEqual(len(calls), len(crawler_runner.REVIEWED_FAILURE_RANGES) + 1)
        self.assertEqual(result["errors"], 1)
        self.assertFalse(crawler_runner.publication_allowed(result["failed"]))


if __name__ == "__main__":
    unittest.main()
