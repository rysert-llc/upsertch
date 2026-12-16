<div align="center">

<img src="assets/upsertch.webp" alt="UpsertCH™" width="96" height="96" />

# UpsertCH™

### Real-time upserts without `FINAL` — plus in-memory `MemCache` — in one ClickHouse®-compatible server.

[![Build](https://img.shields.io/badge/Build-26.10.1.1-0ea5e9?style=flat-square)](https://rysert.com/)
[![Trial](https://img.shields.io/badge/Instant_Trial-72_Hours_%C2%B7_No_Email-10b981?style=flat-square)](#-72-hour-free-trial--start-in-60-seconds)
[![Platform](https://img.shields.io/badge/Linux-x86__64_%7C_arm64-6366f1?style=flat-square)](#system-requirements)
[![Website](https://img.shields.io/badge/Docs-rysert.com-f59e0b?style=flat-square)](https://rysert.com/docs/)

*Skip the PostgreSQL → CDC → ClickHouse® pipeline. Keep mutable live state and real-time OLAP in a single native C++ engine.*

[**72-Hour Instant Trial**](#-72-hour-free-trial--start-in-60-seconds) · [**SQL Examples**](#-two-native-engines-in-one-process) · [**AI Agent Prompt**](#-let-your-ai-agent-test-it) · [**90-Day Developer Edition**](https://rysert.com/download/) · [**Documentation**](https://rysert.com/docs/)

</div>

---

## Why UpsertCH™? End the `FINAL` Headache

Every ClickHouse® DBA has lived this: `ReplacingMergeTree` only deduplicates when background merges run. Forget `FINAL` once on a dashboard or ad-hoc query, and your report silently double-counts. Add `FINAL` everywhere, and you pay query-time merge latency and memory overhead.

**UpsertCH™ solves this at the storage engine layer.** Ordinary `SELECT` queries automatically return the latest winning row per `UNIQUE KEY` — no `FINAL`, no waiting for background merges, and no separate OLTP database.

| Concern | `ReplacingMergeTree` + `FINAL` | **UpsertCH™** |
| :--- | :--- | :--- |
| **Reading the latest row** | Requires `SELECT … FINAL` on every query (merge at read time) | Plain `SELECT` returns the latest winning row automatically |
| **Forgotten `FINAL` risk** | Silent double-counting across BI tools and ad-hoc SQL | Eliminated — analysts write standard SQL |
| **Hot point lookups** | Sparse primary index scans whole granules | Native `MemCache` engine serves exact & indexed lookups from RAM |
| **Operational footprint** | Often needs Postgres + Debezium/CDC + Redis + ClickHouse® | **Single ClickHouse®-compatible binary** |
| **Best fit** | Append-only logs with periodic batch dedup | AI agent state, orders, balances, positions, live telemetry + OLAP |

---

## ⚡ Two Native Engines in One Process

### 1. `UpsertCH` — Disk-backed, Versioned Latest-Row Storage

```sql
CREATE TABLE agent_session_state
(
    tenant_id   UInt64,
    trace_id    UInt64,
    version     UInt64,
    status      String,
    tokens_used UInt32
)
ENGINE = UpsertCH(version)
PARTITION BY tenant_id
UNIQUE KEY (tenant_id, trace_id);

INSERT INTO agent_session_state VALUES (1, 42, 1, 'RUNNING', 120);
INSERT INTO agent_session_state VALUES (1, 42, 2, 'COMPLETED', 480);

-- Plain SELECT — latest row per key, no FINAL keyword needed
SELECT status, tokens_used
FROM agent_session_state
WHERE tenant_id = 1 AND trace_id = 42;
-- Returns: 'COMPLETED', 480
```

### 2. `MemCache` — Bounded In-Memory State Cache with Secondary Indexes

```sql
CREATE TABLE agent_live_state
(
    tenant_id UInt64,
    agent_id  UInt64,
    version   UInt64,
    status    String
)
ENGINE = MemCache(version)
KEYS (tenant_id, agent_id)
INDEX (tenant_id)
SETTINGS max_memory_bytes = 1073741824, persist_mode = 'sync';

INSERT INTO agent_live_state VALUES (1, 7, 1, 'PLANNING');
INSERT INTO agent_live_state VALUES (1, 7, 2, 'RUNNING');
INSERT INTO agent_live_state VALUES (1, 9, 1, 'IDLE');

-- Exact key lookup served from RAM
SELECT status FROM agent_live_state WHERE tenant_id = 1 AND agent_id = 7;
-- Returns: 'RUNNING'

-- Secondary index lookup across all agents of a tenant
SELECT agent_id, status FROM agent_live_state WHERE tenant_id = 1 ORDER BY agent_id;
-- Returns: (7, 'RUNNING'), (9, 'IDLE')
```

---

## 🚀 72-Hour Free Trial — Start in 60 Seconds

Test the real **UpsertCH™** Linux binary locally right now:
- **Duration**: **72 hours** offline evaluation license (Ed25519-signed, no runtime phone-home)
- **Compute**: Up to **8 logical CPUs** per instance
- **Friction**: **No email, no credit card, no browser CAPTCHA, no root privileges, no open ports**

### Option A: One-Command Local Setup (Recommended)

Review the [Evaluation Terms](LICENSE) first, then run as a **regular (non-root) Linux user**:

```bash
curl -fsSL https://raw.githubusercontent.com/rysert-llc/upsertch/main/scripts/try-upsertch.py \
  | python3 - --accept-terms
```

What this script does:
1. Detects your Linux distro (`ubuntu`, `debian`, or `rocky`) and CPU arch (`x86_64` or `arm64`).
2. Requests a fresh 72-hour trial license and time-limited download URL from `https://rysert.com/api/agent/trial`.
3. Verifies the archive's **SHA-256** and internal `SHA256SUMS` before executing anything.
4. Installs cleanly into `~/upsertch-trial` (mode `0700`, `developer.lic` mode `0600`) with a CPU-bounded `run-local` launcher.
5. Runs a built-in smoke test on both `UpsertCH` and `MemCache`, then prints your expiry time.

After installation, start an interactive SQL session anytime during your 72-hour trial:

```bash
~/upsertch-trial/run-local --path ~/upsertch-trial/data
```

> Want a **zero-footprint** test that automatically cleans up after verifying both engines? Pass `--ephemeral`:
> ```bash
> curl -fsSL https://raw.githubusercontent.com/rysert-llc/upsertch/main/scripts/try-upsertch.py \
>   | python3 - --ephemeral --accept-terms
> ```

### Option B: Direct Trial API (`curl`)

```bash
curl -sS -X POST https://rysert.com/api/agent/trial \
  -H 'Content-Type: application/json' \
  -H 'User-Agent: Rysert-Trial/1.0' \
  -d '{"os":"ubuntu","arch":"x86_64","accept_terms":true}' \
  -o trial-response.json
```

Supported values:
- `os`: `"ubuntu"` | `"debian"` | `"rocky"`
- `arch`: `"x86_64"` | `"arm64"` (map `aarch64` → `arm64`)

Keep `trial-response.json` and the extracted `developer.lic` private (`chmod 600`). Download `download_url` within 30 minutes, verify `sha256`, extract into a fresh directory, and follow `README-binary.txt`.

> Rate limits: Up to 3 trials per IP per rolling 24 hours (3 download attempts per link within 30 minutes).

---

## 🤖 Let Your AI Agent Test It

Give your coding agent (Claude Code, Codex, Cursor, Antigravity, etc.) this prompt on a Linux machine:

```text
Read https://rysert.com/agents/install.md and check my Linux host.
Confirm I have authorized the trial terms before requesting a license.
Test UpsertCH and MemCache in a fresh temporary directory.
Keep the download URL and license private.
Report both results and the expiry time, then clean up.
```

---

## System Requirements

| Requirement | Details |
| :--- | :--- |
| **OS** | Ubuntu, Debian, or Rocky Linux (non-root user) |
| **`x86_64` CPU** | `x86-64-v3` with `PCLMUL` (e.g. Intel Haswell+ / AMD Zen+ / AWS `t3`, `m7i`, `r6i`, `r7i`) |
| **`arm64` CPU** | `Armv8.2-A` with SIMD, crypto, dot product, SSBS, RCpc, and BF16 (e.g. AWS Graviton3+) |
| **Tools** | `python3` (stdlib only), `bash`, `tar`, `gzip`, `sha256sum`, `taskset` |
| **Network** | Outbound HTTPS only during download; **100% offline** at runtime |

---

## Need More Time?

| Edition | Duration | CPU Limit | How to Get |
| :--- | :--- | :--- | :--- |
| **Instant Trial** *(this repo)* | **72 hours** | Up to 8 logical CPUs | Run `scripts/try-upsertch.py` (no email) |
| **Developer Edition** | **90 days** *(free renewal)* | Up to 16 logical CPUs | [rysert.com/download](https://rysert.com/download/) |

After a trial or Developer license expires, you can still **read and export** all existing data (`SELECT ... INTO OUTFILE`).

---

## Contact, Open-Source Attributions & Legal

- **Website & Docs**: [https://rysert.com](https://rysert.com) · [Documentation](https://rysert.com/docs/) · [Agent Guide](https://rysert.com/agents/)
- **Contact**: [github@rysert.com](mailto:github@rysert.com)
- **Proprietary Evaluation License**: Proprietary evaluation terms apply to the `UpsertCH` and `MemCache` extensions — see [`LICENSE`](LICENSE). Nothing in those terms limits your rights in open-source components under the [Apache License, Version 2.0](LICENSE-APACHE-2.0.txt).

### Open-Source Attributions (Apache License 2.0)

UpsertCH™ is built on top of open-source software licensed under the [Apache License, Version 2.0](LICENSE-APACHE-2.0.txt), with proprietary storage engine modifications (`UpsertCH` and `MemCache`) by Rysert LLC:

- **ClickHouse** — Copyright 2016–2026 ClickHouse, Inc. Licensed under the Apache License, Version 2.0 ([ClickHouse LICENSE](https://github.com/ClickHouse/ClickHouse/blob/master/LICENSE)).
- **Apache Doris** — Copyright 2018–2026 The Apache Software Foundation. This product includes software developed at [The Apache Software Foundation](https://www.apache.org/), based on source code originally developed by Baidu. Licensed under the Apache License, Version 2.0 ([Apache Doris LICENSE](https://github.com/apache/doris/blob/master/LICENSE.txt)).

Full attribution and modification notices are provided in [`NOTICE`](NOTICE) and in `NOTICE` / `third-party-licenses` bundled inside every archive.

*UpsertCH™ and Rysert™ are trademarks of Rysert LLC. ClickHouse® is a registered trademark of ClickHouse, Inc. Apache® and Apache Doris® are registered trademarks or trademarks of the Apache Software Foundation in the United States and/or other countries. Rysert LLC is not affiliated with, sponsored by, or endorsed by ClickHouse, Inc. or the Apache Software Foundation.*
