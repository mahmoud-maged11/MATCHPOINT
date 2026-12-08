# Integration Contracts

The pipeline is Collector → PostgreSQL Bronze → dbt Silver/Gold → protected ClickHouse release → release-pinned backend. Airflow owns orchestration and gates. Publication must retain candidate validation, lock ownership, manifests, active-pointer validation, and last-known-good release protection. Phase 2 checkpoint: `83f80be`; accepted release: `phase2_initial_20261204T080043Z`.

WS01 Phase 0 and Phase 1 are complete for Collector implementation and isolated regression coverage. The active Collector contract has seven supported sources and eight collection units; Bayt is not routable or modeled by the active Collector. Historical scraper modules and stored evidence remain for compatibility and preservation. Live aggregate classification and downstream release/consumer acceptance remain open in their owning workstreams; they do not block Collector architecture work. Fixture validation does not replace live data acceptance.
