"""MATCHPOINT operational collector CLI."""
import argparse
import json
import sys
from pathlib import Path

from scrapers.source_config import SOURCE_CONFIGS
from scrapers.sources.wuzzuf import WuzzufScraper
from scrapers.sources.wuzzuf_api import WuzzufAPIScraper
from scrapers.sources.egyincs import EgyincsScraper
from scrapers.sources.itida import ITIDAScraper
from scrapers.sources.nti import NTIScraper
from scrapers.sources.devpost import DevpostScraper


def build_parser():
    parser = argparse.ArgumentParser(description="MATCHPOINT Data Collection")
    parser.add_argument("--source", required=True, choices=["wuzzuf", "egyincs", "itida", "nti", "devpost"])
    parser.add_argument("--mode", choices=["html", "api", "live"])
    parser.add_argument("--storage", choices=["json", "postgres", "both"], default="json")
    parser.add_argument("--load-strategy", choices=["bounded", "full", "incremental"], default="bounded")
    parser.add_argument("--bootstrap", action="store_true")
    parser.add_argument("--html-path")
    parser.add_argument("--details-dir")
    parser.add_argument("--output", type=Path)
    parser.add_argument("--max-jobs", type=int, default=None)
    parser.add_argument("--page-size", type=int, default=20)
    parser.add_argument("--max-pages", type=int, default=None)
    parser.add_argument("--endpoint", choices=["all", "jobs", "lp_course"])
    return parser


def validate(args, parser, incremental_window=None, *, validation_only=False):
    if args.storage in {"postgres", "both"} and args.source == "egyincs" and args.endpoint not in {"jobs", "lp_course"}:
        parser.error("persistent Egyincs collection requires one explicit endpoint")
    if args.storage in {"postgres", "both"} and args.load_strategy == "full":
        # Full is an explicit operator decision, never selected by Airflow defaults.
        pass
    if args.bootstrap and args.load_strategy != "incremental":
        parser.error("--bootstrap requires incremental collection")

    if args.load_strategy == "incremental":
        if args.source != "egyincs":
            parser.error("incremental collection is supported only for Egyincs")
        if args.storage not in {"postgres", "both"}:
            parser.error("incremental collection requires persistent storage")
        if args.endpoint not in {"jobs", "lp_course"}:
            parser.error("incremental collection requires one explicit endpoint")
    if args.source != "egyincs" and args.endpoint is not None:
        parser.error("--endpoint is only supported by Egyincs")
    if args.storage == "both" and args.output is None:
        parser.error("--output is required when storage is both")
    if args.storage == "postgres" and args.output:
        parser.error("--output cannot be combined with postgres storage")
    if args.source == "wuzzuf":
        mode = args.mode or ("html" if args.html_path else "api")
        if mode == "html":
            if not args.html_path:
                parser.error("--html-path is required for Wuzzuf HTML mode")
            scraper = WuzzufScraper(html_path=args.html_path)
        elif mode == "api":
            if args.html_path:
                parser.error("--html-path is not supported in API mode")
            scraper = WuzzufAPIScraper(max_jobs=args.max_jobs, page_size=args.page_size, max_pages=args.max_pages)
        else:
            parser.error("Wuzzuf supports html or api mode")
    elif args.source == "egyincs":
        if args.mode not in (None, "api") or args.html_path:
            parser.error("Egyincs supports API collection only")
        collector_kwargs = {
            "max_jobs": args.max_jobs,
            "page_size": args.page_size,
            "max_pages": args.max_pages,
            "endpoint": args.endpoint or "all",
        }
        if args.load_strategy == "full" and args.endpoint == "jobs":
            collector_kwargs["optional_company_enrichment"] = True
        if incremental_window is not None:
            collector_kwargs["incremental_window"] = incremental_window

        if validation_only:
            return "api", None
        mode, scraper = "api", EgyincsScraper(**collector_kwargs)
    elif args.source == "itida":
        if args.mode not in (None, "html", "live") or args.html_path:
            parser.error("ITIDA supports live HTML collection only")
        mode, scraper = "live", ITIDAScraper(max_jobs=args.max_jobs, max_pages=args.max_pages)
    elif args.source == "nti":
        if args.mode not in (None, "html", "live") or args.html_path:
            parser.error("NTI supports live HTML collection only")
        mode, scraper = "live", NTIScraper(max_jobs=args.max_jobs, max_pages=args.max_pages)
    else:
        if args.mode not in (None, "api") or args.html_path or args.details_dir:
            parser.error("Devpost supports API collection only")
        mode, scraper = "api", DevpostScraper(max_jobs=args.max_jobs, max_pages=args.max_pages)
    return mode, scraper


def main(argv=None, *, cli_exit_contract=False):
    parser = build_parser()
    args = parser.parse_args(argv)

    for field in ("max_jobs", "max_pages"):
        value = getattr(args, field)
        if value is not None and value <= 0:
            parser.error(f"{field} must be positive")

    if args.load_strategy == "bounded":
        if args.max_jobs is None:
            args.max_jobs = 20
        if args.max_pages is None:
            args.max_pages = 10
    import os
    run_id = os.environ.get("MATCHPOINT_COLLECTION_RUN_ID") if args.storage in {"postgres", "both"} else None
    if args.storage in {"postgres", "both"}:
        if run_id is None:
            parser.error("MATCHPOINT_COLLECTION_RUN_ID is required for persistent collection")
        from uuid import UUID
        try:
            run_id = str(UUID(run_id))
        except (ValueError, TypeError, AttributeError):
            parser.error("MATCHPOINT_COLLECTION_RUN_ID must be a UUID")
        if not os.environ.get("REJECTION_FINGERPRINT_KEY"):
            parser.error("REJECTION_FINGERPRINT_KEY is required for persistent collection")
        if len(os.environ["REJECTION_FINGERPRINT_KEY"].encode("utf-8")) < 32:
            parser.error("REJECTION_FINGERPRINT_KEY must contain at least 32 bytes")

    mode, scraper = validate(
        args, parser,
        validation_only=args.load_strategy == "incremental",
    )
    run_registered = False
    checkpoint_intent = None

    try:
        if args.load_strategy == "incremental":
            from datetime import datetime, timezone
            from scrapers.checkpoint_intent import CheckpointIntent
            from scrapers.storage.bronze import get_checkpoint

            checkpoint = get_checkpoint(
                source=args.source,
                scope=args.endpoint,
            )

            checkpoint_intent = CheckpointIntent.build(
                run_id=run_id,
                source_name=args.source,
                collection_scope=args.endpoint,
                checkpoint=checkpoint,
                bootstrap=args.bootstrap,
                now=datetime.now(timezone.utc),
            )

            mode, scraper = validate(
                args,
                parser,
                incremental_window=checkpoint_intent.window,
            )

        if run_id is not None:
            from scrapers.storage.bronze import persist_running_run
            scope = args.endpoint if args.source == "egyincs" else "default"
            registration_kwargs = {}
            if checkpoint_intent is not None:
                registration_kwargs["checkpoint_intent"] = checkpoint_intent

            persist_running_run(
                run_id=run_id,
                source=args.source,
                scope=scope,
                mode=mode,
                strategy=args.load_strategy,
                **registration_kwargs,
            )
            run_registered = True

        opportunities = scraper.run(run_id=run_id) if run_id is not None else scraper.run()
        source_stats = getattr(scraper, "stats", {})
        stop_reason = getattr(scraper, "stop_reason", "requested_limit")
        eligible_rejections = (
            args.source == "egyincs"
            and args.load_strategy == "full"
            and hasattr(scraper, "rejection_policy_satisfied")
            and scraper.rejection_policy_satisfied()
        )
        rejection_completion = None
        if eligible_rejections:
            rejection_completion = {
                "policy": "egyincs-isolated-opportunity-type-v1",
                "stop_reason": stop_reason,
                "source_fetched": source_stats.get("fetched", 0),
                "source_accepted": source_stats.get("accepted", 0),
                "source_invalid": source_stats.get("invalid", 0),
                "duplicates": source_stats.get("duplicates", 0),
                "unpublished": source_stats.get("unpublished", 0),
            }
        if (stop_reason == "source_exhausted"
                and getattr(scraper, "invalid_records", [])
                and not eligible_rejections):
            stop_reason = "parsing_error"
        if (
            args.source == "egyincs"
            and getattr(scraper, "stats", {}).get(
                "company_enrichment_deferred", 0
            ) > 0
            and not (args.load_strategy == "full" and args.endpoint == "jobs"
                     and getattr(scraper, "optional_company_enrichment", False)
                     and source_stats.get("company_enrichment_optional", -1)
                         == source_stats.get("company_enrichment_deferred", 0))
        ):
            stop_reason = "source_error"

        if stop_reason not in {"source_exhausted", "requested_limit", "repeated_page",
                               "unsupported_record", "parsing_error", "source_error"}:
            raise ValueError("Invalid collection stop reason")

        if checkpoint_intent is not None:
            if (
                stop_reason != "source_exhausted"
                or getattr(scraper, "invalid_records", [])
                or not scraper.incremental_coverage_verified()
            ):
                if stop_reason == "source_exhausted":
                    stop_reason = "parsing_error"

        if args.storage in {"postgres", "both"}:
            from scrapers.storage.bronze import persist_collection
            endpoint = args.endpoint if args.source == "egyincs" else None
            persistence_kwargs = {}
            if checkpoint_intent is not None:
                persistence_kwargs["checkpoint_intent"] = checkpoint_intent

            evidence = persist_collection(opportunities, source=args.source, scope=endpoint or "default", mode=mode,
                                          strategy=args.load_strategy, run_id=run_id,
                                          invalid_records=getattr(scraper, "invalid_records", []),
                                          status="completed" if stop_reason == "source_exhausted" else "partial",
                                          completion_evidence=rejection_completion,
                                          **persistence_kwargs)
            run_id = evidence["run_id"]
        else:
            evidence = {"run_id": run_id, "persistence_status": "not_requested"}
        if args.output:
            args.output.parent.mkdir(parents=True, exist_ok=True)
            args.output.write_text(json.dumps([x.model_dump(mode="json") for x in opportunities],
                                              ensure_ascii=False, indent=2), encoding="utf-8")
        if args.storage in {"postgres", "both"}:
            # Bronze returns its own counters. Keep those values and add the
            # traversal evidence the Airflow rejection policy requires.
            print(json.dumps({**evidence, "operation": "collection", "source": args.source,
                              "collection_scope": endpoint or "default",
                              "load_strategy": args.load_strategy,
                              "stop_reason": stop_reason, "accepted": evidence["accepted"],
                              "rejected": evidence.get("rejected", 0),
                              "rejection_policy": "egyincs-isolated-opportunity-type-v1" if eligible_rejections else None,
                              "counters": {**evidence.get("counters", {}),
                                           "received": evidence.get("counters", {}).get("received", evidence.get("accepted", 0) + evidence.get("rejected", 0)),
                                           "accepted": evidence["accepted"],
                                           "rejected": evidence.get("rejected", 0),
                                           "invalid": source_stats.get("invalid", 0),
                                           "fetched": source_stats.get("fetched", 0),
                                           "source_accepted": source_stats.get("accepted", 0),
                                           "duplicates": source_stats.get("duplicates", 0),
                                           "unpublished": source_stats.get("unpublished", 0),
                                           "pages": source_stats.get("pages", 0)}}))
        if cli_exit_contract and evidence.get("status") == "partial":
            return 2
        return opportunities
    except Exception as exc:
        # Finalize through an independent transaction; never expose raw exception text.
        failure_recorded = False
        if run_registered:
            try:
                from scrapers.storage.bronze import mark_run_failed
                failure_recorded = mark_run_failed(
                    run_id=run_id,
                    error_type=type(exc).__name__,
                )
            except Exception:
                # Preserve the original error and suppress secondary DB diagnostics.
                failure_recorded = False

        print(json.dumps({
            "operation": "collection",
            "source": args.source,
            "status": "failed",
            "run_id": run_id,
            "error_type": type(exc).__name__,
            "run_failure_recorded": failure_recorded,
        }), file=sys.stderr)
        return 1


if __name__ == "__main__":
    result = main(cli_exit_contract=True)
    if isinstance(result, int):
        raise SystemExit(result)
