"""Load validated tables + facts + enterprise parameters into the database (SQLite default)."""

import _bootstrap  # noqa: F401

from omnitwin.platform import OmniTwinPlatform

p = OmniTwinPlatform()
counts = p.ensure_database()
print(f"provenance={p.data.provenance.value} dq_passed={p.data.quality.passed} db={p.db_url}")
for t, n in counts.items():
    print(f"  {t:28s} {n:>8,}")
