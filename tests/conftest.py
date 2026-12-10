import pytest

from omnitwin.data_engineering.loader import load_enterprise_data
from omnitwin.platform import OmniTwinPlatform


@pytest.fixture(scope="session")
def data():
    return load_enterprise_data(n_orders=8000, seed=7)


@pytest.fixture(scope="session")
def ent(data):
    return data.enterprise


@pytest.fixture(scope="session")
def platform(data, tmp_path_factory):
    p = OmniTwinPlatform(data=data, seed=7, artifacts_dir=tmp_path_factory.mktemp("artifacts"))
    p.ensure_database()
    return p
