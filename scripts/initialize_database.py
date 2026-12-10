"""Load validated tables + facts + enterprise parameters into the database (SQLite default)."""

import _bootstrap  # noqa: F401

from sqlalchemy.engine import make_url

from omnitwin.platform import OmniTwinPlatform

p = OmniTwinPlatform()
counts = p.ensure_database()
print(
    f"provenance={p.data.provenance.value} dq_passed={p.data.quality.passed} database={make_url(p.db_url).get_backend_name()}"
)
for t, n in counts.items():
    print(f"  {t:28s} {n:>8,}")
