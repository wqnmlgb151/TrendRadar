<div align="center">

# Hot-Opinion Big Data Analytics Platform

A batch + streaming data platform for trending news: multi-source collection, Kafka buffering, HDFS/Hive warehouse, Spark batch/stream processing, MySQL serving, FastAPI + ECharts dashboard.

**[中文](README.md)** | **English**

</div>

## Overview

Built on TrendRadar's multi-source collection layer, this project implements an end-to-end data pipeline. The ingestion layer normalizes hot-list events into Kafka; the batch layer builds ODS/DWD/DWS layers, ADS reports and MLlib models; the streaming layer provides 5-minute hot-word and sentiment windows plus a clickable news feed; the serving layer queries MySQL through FastAPI and renders the dashboard with ECharts.

## Capabilities

- **Multi-source ingestion**: hot lists, RSS, and web search normalized into one event contract.
- **Realtime news feed**: individual stories with direct links to the original articles, filterable by platform, sentiment, and keyword.
- **Realtime windows**: 5-minute windows, 1-minute slide, 10-minute watermark.
- **Warehouse layering**: ODS / DWD / DWS / ADS with Parquet and Hive external tables.
- **Reports and mining**: platform activity, keyword TopN, sentiment trend, KMeans and LDA (offline: 8 clusters + 8 topics = 16 rows).
- **Dashboard**: FastAPI + ECharts, 10-second polling and a 1-second page clock.
- **Theme switching**: five palettes (Midnight, Obsidian, Emerald, Crimson, Paper) persisted locally.
- **Language switching**: Chinese / English UI for filters, sentiment labels, charts, status and footer, persisted locally.
- **Sentiment trend basis**: uses the source item publish time when available (e.g. ifeng `extra.date`), otherwise NewsNow source `updatedTime`, falling back to first-seen time; never repeated collection windows.
- **Custom lookback**: chart lookback supports last N minutes or a custom start/end time range (up to 366 days), persisted locally.
- **Configurable collect interval**: the dashboard sets the background crawl interval (1/5/10/15/30/60 min) to tune load; the API scheduler replaces the legacy systemd timer.
- **Operations**: systemd services, scheduled crawl, hourly batch, HDFS checkpoints.

## Architecture

```text
TrendRadar (multi-source)
        ↓
     Producer
        ↓
      Kafka
   ┌────┴─────────────┐
   ↓                  ↓
Spark ODS ingest   Spark Streaming
   ↓                  ↓
HDFS / Hive         realtime windows + news feed
ODS → DWD → DWS           ↓
   ↓                    MySQL
Spark SQL / MLlib         ↓
   ↓                  FastAPI
ADS → MySQL ───────→ ECharts dashboard
```

## Stack

| Layer | Component | Purpose |
|-------|-----------|---------|
| Ingestion | TrendRadar + Producer | Normalize source data into events |
| Messaging | Kafka 3.7 (KRaft) | Decoupling, buffering, replay |
| Storage | HDFS 3.3 + Hive 3.1 | ODS/DWD/DWS/ADS external tables |
| Compute | Spark 3.5 | Structured Streaming + SQL + MLlib |
| Serving | MySQL 8 + FastAPI | Realtime tables, ADS mirror, query API |
| UI | ECharts | Single-page dashboard with local assets |

## Quick Start

```bash
uv sync --extra bigdata
uv run python -m bigdata.tools.doctor --profile medium-20g
uv run python -m bigdata.ingest.producer --db output/news/2025-12-27.db --sink dry-run
```

For VM deployment, services, and data cadence, see [`docs/bigdata/runbook.md`](docs/bigdata/runbook.md).

## Repository Layout

```text
bigdata/        # ingestion, warehouse, streaming, batch/MLlib, FastAPI/ECharts
infra/          # Hadoop/Hive/Spark/Kafka/MySQL configs, systemd, profiles
docs/bigdata/   # architecture, event contract, results, runbook, defense slides
config/         # TrendRadar configuration
trendradar/     # TrendRadar application layer
```

## Documentation

- [Architecture and data flow](docs/bigdata/architecture.md)
- [Measured results and reproduction](docs/bigdata/results.md)
- [End-to-end process and principles (Chinese)](docs/bigdata/full-process.md)
- [Data flow explained for beginners (Chinese)](docs/bigdata/data-flow-explained.md)
- [Runbook](docs/bigdata/runbook.md)
- [Single-file defense slides](docs/bigdata/defense.html)

## Versions

- `master`: engineering showcase branch.
- Milestone tags: `bigdata-v0.1-scaffold` → `bigdata-v1.10.1`.

## License and Attribution

GPL-3.0. Built on the application layer of [sansan0/TrendRadar](https://github.com/sansan0/TrendRadar). The big-data pipeline does not modify TrendRadar's original collection, reporting, or notification logic.

## Relationship to Upstream TrendRadar

This project reuses [TrendRadar](https://github.com/sansan0/TrendRadar)'s application and collection layers and adds a big-data pipeline around them. TrendRadar's original feature, configuration, deployment, and changelog documentation is no longer duplicated here; see the upstream repository and the `config/` and `trendradar/` code when needed.

