"""Generate figures and summaries solely from archived samples."""

import csv
import os
import json
from collections import defaultdict
from pathlib import Path
from statistics import median
from math import ceil

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

OUT = Path(__file__).resolve().parents[1] / "docs/validation"
RECHECK = os.getenv("HUB_RECHECK") == "1"
if RECHECK:
    OUT /= "recheck"
plt.rcParams.update(
    {
        "font.family": "Microsoft YaHei",
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.edgecolor": "#dbe1ef",
        "text.color": "#23385e",
        "axes.labelcolor": "#384c73",
        "xtick.color": "#40547c",
        "ytick.color": "#40547c",
        "axes.titleweight": "bold",
        "axes.titlepad": 13,
        "figure.facecolor": "#f6f5f9",
        "axes.facecolor": "#f6f5f9",
        "axes.unicode_minus": False,
    }
)
colors = ["#49609c", "#818dc0", "#298e86", "#c47352"]


def save(fig, name):
    fig.savefig(OUT / (name + ".png"), dpi=175, bbox_inches="tight", pad_inches=0.28)
    plt.close(fig)


def aggregate(file, keys, metric, scale):
    groups = defaultdict(list)
    with (OUT / file).open(encoding="utf8") as f:
        for r in csv.DictReader(f):
            groups[tuple(r[k] for k in keys)].append(r)
    summary = {}
    for k, rows in groups.items():
        values = sorted(float(r[metric]) / scale for r in rows)
        summary[k] = [len(values), median(values), values[ceil(len(values) * 0.95) - 1]]
        if "group_ns" in rows[0]:
            summary[k] += [
                sum(int(r["status"]) != 200 for r in rows),
                len(rows) * 1e9 / int(rows[0]["group_ns"]),
            ]
    return summary


def write(name, headers, summary):
    with (OUT / name).open("w", encoding="utf8", newline="") as f:
        w = csv.writer(f)
        w.writerow(headers)
        for key, values in summary.items():
            w.writerow([*key, *values])


crypto = aggregate("crypto.csv", ["algorithm", "operation", "bytes"], "us_per_op", 1)
write("crypto-summary.csv", ["algorithm", "operation", "bytes", "rounds", "p50_us", "p95_us"], crypto)


def bars(ax, title, labels, values, ylabel):
    ax.set_title(title, loc="left")
    ax.set_ylabel(ylabel)
    boxes = ax.bar(labels, values, color=colors[: len(labels)], width=0.58)
    ax.set_ylim(0, max(values) * 1.25)
    ax.bar_label(boxes, fmt="%.2f", padding=4)


def lines(ax, title, labels, series, ylabel):
    ax.set_title(title, loc="left")
    ax.set_ylabel(ylabel)
    ax.grid(axis="y", alpha=0.2)
    for i, (label, values) in enumerate(series):
        ax.plot(labels, values, marker="o", linewidth=2, color=colors[i], label=label)
    ax.set_ylim(bottom=0)
    ax.legend(frameon=False, fontsize=9)


fig, axes = plt.subplots(2, 2, figsize=(12.8, 8.3), layout="constrained")
names = ["PBKDF2-SHA256", "bcrypt", "Argon2id"]
bars(
    axes[0, 0],
    "口令派生 · 单次中位数",
    names,
    [crypto[n, "derive", "24"][1] / 1000 for n in names],
    "毫秒",
)
ax = axes[0, 1]
for i, op in enumerate(["sign", "verify"]):
    b = ax.bar(
        np.arange(2) + 0.17 * (2 * i - 1),
        [crypto[n, op, "384"][1] for n in ["ECDSA-P256", "Ed25519"]],
        width=0.34,
        color=colors[i],
        label=["签名", "验签"][i],
    )
    ax.bar_label(b, fmt="%.1f", padding=3)
ax.set_xticks([0, 1], ["ECDSA P-256", "Ed25519"])
ax.set_ylabel("微秒")
ax.set_title("签名与验签 · 384 字节", loc="left")
ax.set_ylim(0, ax.get_ylim()[1] * 1.2)
ax.legend(frameon=False)
sizes = ["1024", "16384", "65536"]
for i, op in enumerate(["encrypt", "decrypt"]):
    lines(
        axes[1, i],
        "AES-GCM " + ["加密（含随机 nonce）", "解密"][i],
        ["1 KiB", "16 KiB", "64 KiB"],
        [(n, [crypto[n, op, k][1] for k in sizes]) for n in ["AES-128-GCM", "AES-256-GCM"]],
        "微秒",
    )
save(fig, "crypto")
fig, axes = plt.subplots(1, 2, figsize=(12, 4.2), layout="constrained")
for ax, title, pairs in [
    (
        axes[0],
        "规范化与平台签名",
        [("digest+encode", "摘要与规范化"), ("digest+encode+sign", "加上 Ed25519 签名")],
    ),
    (
        axes[1],
        "私密文章处理",
        [("encode", "JSON 编码"), ("envelope", "编码与信封加密"), ("open", "解封、解密与解析")],
    ),
]:
    lines(
        ax,
        title,
        ["1 KiB", "16 KiB", "64 KiB"],
        [(label, [crypto[n, "pipeline", s][1] for s in sizes]) for n, label in pairs],
        "微秒",
    )
save(fig, "overhead")
api = {}
for stage in ["run1", "run2", "run3"] if RECHECK else ["before", "after"]:
    for key, row in aggregate(
        "http-" + stage + ".csv", ["articles", "clients", "endpoint"], "elapsed_ns", 1e6
    ).items():
        api[stage, *key] = row
write(
    "http-summary.csv",
    ["stage", "articles", "clients", "endpoint", "requests", "p50_ms", "p95_ms", "errors", "req_s"],
    api,
)
if RECHECK:
    pooled = defaultdict(list)
    durations = defaultdict(int)
    for stage in ("run1", "run2", "run3"):
        with (OUT / f"http-{stage}.csv").open(encoding="utf8") as f:
            rows = list(csv.DictReader(f))
        groups = defaultdict(list)
        for row in rows:
            k = tuple(row[x] for x in ("articles", "clients", "endpoint"))
            groups[k].append(row)
        assert len(groups) == 27
        for k, samples in groups.items():
            assert len(samples) == 48 and all(int(row["status"]) == 200 for row in samples)
            pooled[k].extend(float(row["elapsed_ns"]) / 1e6 for row in samples)
            durations[k] += int(samples[0]["group_ns"])
    combined = {}
    for k, values in pooled.items():
        n = len(values)
        combined[k] = [n, median(values), sorted(values)[ceil(n * 0.95) - 1], n * 1e9 / durations[k]]
    write(
        "combined.csv",
        ["articles", "clients", "endpoint", "requests", "p50_ms", "p95_ms", "req_s"],
        combined,
    )
else:
    combined = {key[1:]: value for key, value in api.items() if key[0] == "after"}

fig, axes = plt.subplots(2, 3, figsize=(15, 8), layout="constrained")
for i, endpoint in enumerate(["latest", "search", "detail"]):
    for j, stat in enumerate([1, 2]):
        lines(
            axes[j, i],
            ["最新文章", "关键词搜索", "文章详情"][i] + " · " + ["P50", "P95"][j],
            ["1 人", "4 人", "8 人"],
            [
                (size + " 篇", [combined[size, n, endpoint][stat] for n in ["1", "4", "8"]])
                for size in ["100", "1000", "5000"]
            ],
            "毫秒",
        )
save(fig, "api")
if RECHECK:
    keys = ["operation", "bytes"]
    stats = [
        aggregate("writes.csv", keys, metric, scale)
        for metric, scale in [("request_ns", 1e6), ("component_ns", 1e6), ("share_pct", 1)]
    ]
    merged = {k: [v[0], *[n for series in stats for n in series[k][1:]]] for k, v in stats[0].items()}
    write(
        "write-summary.csv",
        [
            *keys,
            "requests",
            "p50_ms",
            "p95_ms",
            "stage_p50_ms",
            "stage_p95_ms",
            "share_p50_pct",
            "share_p95_pct",
        ],
        merged,
    )
    fig, axes = plt.subplots(1, 3, figsize=(15, 4.8), layout="constrained")
    for ax, series, title, units in zip(
        axes,
        stats,
        ["创建请求总耗时", "签名或加密并写入版本记录", "该步骤占单次请求时间的比例"],
        ["毫秒", "毫秒", "百分比"],
    ):
        lines(
            ax,
            title + " · P50",
            ["1 KiB", "16 KiB", "64 KiB"],
            [
                (label, [series[mode, size][1] for size in sizes])
                for mode, label in [("sign", "公开发布"), ("envelope", "私密保存")]
            ],
            units,
        )
    save(fig, "writes")
else:
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.4), layout="constrained")
    for ax, metric, label, scale in zip(
        axes, ["lcp_ms", "encoded_bytes"], ["最大内容绘制（毫秒）", "资源响应体（KiB）"], [1, 1024]
    ):
        vals = []
        for width in [390, 1440]:
            for stage in ["before", "after"]:
                rows = json.loads((OUT / (stage + ".json")).read_text(encoding="utf8"))
                vals.append(median([r[metric] / scale for r in rows if r["width"] == width]))
        bars(ax, label, ["390 前", "390 后", "1440 前", "1440 后"], vals, "")
    save(fig, "first-load")
print("Matplotlib", matplotlib.__version__, "NumPy", np.__version__)
