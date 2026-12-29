#!/usr/bin/env python3
"""Benchmark the Phase 2 blocking decision path (pure Python)."""
import os, sys, time
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from core.blocking import BlockingEngine, parse_filter_list

rules = parse_filter_list(os.path.join(os.path.dirname(__file__), "..", "filters.txt"))
engine = BlockingEngine(rules)
cases = [
    ("ads.doubleclick.net", "news.example.com"),       # blocked ads
    ("www.google-analytics.com", "example.com"),        # blocked trackers
    ("cdn.example.com", "www.example.com"),             # first-party
    ("images.unsplash.com", "example.com"),             # no rule
    ("connect.facebook.net", "example.com"),            # social, standard allow
]
N = 200_000
start = time.perf_counter()
blocked = 0
for i in range(N):
    host, page = cases[i % len(cases)]
    if engine.decide(host, page, allowlisted_sites=frozenset({"paused.example"})):
        blocked += 1
elapsed = time.perf_counter() - start
print(f"rules={len(rules)} decisions={N} blocked={blocked}")
print(f"elapsed={elapsed:.3f}s  per-decision={elapsed/N*1e6:.2f} us  "
      f"decisions/sec={N/elapsed:,.0f}")
