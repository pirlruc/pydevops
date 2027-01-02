"""pytest 9 dropped the private ``_nodeid`` attribute. mutmut 3.8 still reads it."""

import pytest
from _pytest.nodes import Item

if not hasattr(Item, '_nodeid'):
    setattr(Item, '_nodeid', property(lambda self: self.nodeid))


@pytest.fixture
def no_org_deny_list(
    tmp_path_factory: pytest.TempPathFactory, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Let a matching test use its own deny list; the org entries have their own tests."""
    profile = tmp_path_factory.mktemp('org') / 'profile.yml'
    profile.write_text('license_deny_list: []\nlicense_allow_list: []\n', encoding='utf-8')
    monkeypatch.setenv('LICENSE_THRESHOLDS_PATH', str(profile))
