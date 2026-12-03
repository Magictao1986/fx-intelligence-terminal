from app.db.models import SystemSetting, WatchlistItem, Workspace
from app.db.seed import run_seed


def test_deleted_defaults_do_not_resurrect(demo_env):
    from app.db.session import get_session_factory, init_db
    init_db()
    session = get_session_factory()()
    run_seed(session)
    session.query(WatchlistItem).delete()
    session.query(Workspace).delete()
    session.commit()
    run_seed(session)
    assert session.query(WatchlistItem).count() == 0
    assert session.query(Workspace).count() == 0
    assert session.get(SystemSetting, "seed.defaults.v1") is not None
    session.close()
