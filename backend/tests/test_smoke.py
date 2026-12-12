from app.models import Base


def test_identity_tables_are_registered() -> None:
    expected = {
        "people",
        "users",
        "roles",
        "permissions",
        "user_role_assignments",
        "role_permissions",
        "user_sessions",
        "refresh_tokens",
    }

    assert expected <= set(Base.metadata.tables)
