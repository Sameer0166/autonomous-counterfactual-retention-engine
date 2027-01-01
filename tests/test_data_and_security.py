import socket

import joblib
import numpy as np
import pandas as pd
import pytest
from cryptography.fernet import Fernet

from app import backup, db_store, security
from app.data_prep import MAX_UPLOAD_MB, REQUIRED_FEATURES, UploadError, prepare_dataset_safely, read_upload
from app.security import BackendChanged, is_allowed_api_url, is_safe_webhook_url, sanitize_for_export
from conftest import ROOT, reset_db_state

SCORED = ROOT / "data" / "processed" / "scored_crm_test.csv"
MODEL = ROOT / "models" / "causal_forest_crm.joblib"


def test_causal_forest_predictions_are_unchanged():
    artifact, data = joblib.load(MODEL), pd.read_csv(SCORED)
    preds = artifact["model"].effect(data[artifact["feature_cols"]]).ravel()
    np.testing.assert_allclose(np.round(preds, 4), data["pred_cate_cf"], atol=1e-9)  # stored to 4 d.p.
    cleaned, _ = prepare_dataset_safely(data, artifact)
    assert len(cleaned) == len(data)
    np.testing.assert_allclose(cleaned["pred_cate_cf"], data["pred_cate_cf"], atol=1e-3)


def _csv(frame: pd.DataFrame) -> bytes:
    return frame.to_csv(index=False).encode()


GOOD = pd.DataFrame({"tenure": [3, 40], "mrr": ["$1,200", "80"], "tickets": [0, 2], "plan_type": ["annual", "monthly"]})


def test_upload_with_aliases_and_currency_is_cleaned():
    cleaned, report = prepare_dataset_safely(read_upload(_csv(GOOD)), None)
    assert list(cleaned["monthly_spend"]) == [1200.0, 80.0]
    assert list(cleaned["is_annual_plan"]) == [1, 0]
    assert report["rows_final"] == 2


@pytest.mark.parametrize("content", [
    b"x" * (MAX_UPLOAD_MB * 1024 * 1024 + 1),
    b"\x00\x01binary",
    b"tenure_months,monthly_spend,support_tickets\n",
    b"name,colour\na,b\n",
    b"tenure,Tenure ,mrr,tickets\n1,2,3,4\n",
    b"",
])
def test_bad_uploads_are_rejected(content):
    with pytest.raises(UploadError):
        read_upload(content)


def test_infinite_values_are_replaced_and_text_columns_rejected():
    frame = pd.DataFrame({"tenure_months": [1, 2, 3], "monthly_spend": [np.inf, 50, 70], "support_tickets": [1, -np.inf, 2]})
    cleaned, _ = prepare_dataset_safely(read_upload(_csv(frame)), None)
    assert np.isfinite(cleaned[REQUIRED_FEATURES].to_numpy(dtype=float)).all()
    frame["monthly_spend"] = ["a", "b", "c"]
    with pytest.raises(UploadError):
        prepare_dataset_safely(read_upload(_csv(frame)), None)


def test_spreadsheet_formulas_are_neutralised_on_export():
    frame = pd.DataFrame({"=cmd": ["=HYPERLINK(1)", "@SUM(A1)", "+1", "safe"], "value": [-1.5, 2, 3, 4]})
    safe = sanitize_for_export(frame)
    assert list(safe["'=cmd"]) == ["'=HYPERLINK(1)", "'@SUM(A1)", "'+1", "safe"]
    assert list(safe["value"]) == [-1.5, 2, 3, 4]


def test_webhook_urls_are_restricted(monkeypatch):
    def resolve_to(address):
        monkeypatch.setattr(security.socket, "getaddrinfo",
                            lambda *a, **k: [(socket.AF_INET, socket.SOCK_STREAM, 6, "", (address, 443))])

    allowed = ["app.windmill.dev"]
    resolve_to("93.184.216.34")
    assert is_safe_webhook_url("https://app.windmill.dev/api/x", allowed)
    for url in ("http://app.windmill.dev/x", "https://evil.test/x", "https://user@app.windmill.dev/x",
                "https://app.windmill.dev.evil.test/x", "file:///etc/passwd", "https://169.254.169.254/latest"):
        assert not is_safe_webhook_url(url, allowed), url
    for private in ("127.0.0.1", "10.0.0.5", "169.254.169.254", "192.168.1.1"):
        resolve_to(private)
        assert not is_safe_webhook_url("https://app.windmill.dev/x", allowed), private


def test_scoring_api_url_rules():
    assert is_allowed_api_url("http://127.0.0.1:8000") and is_allowed_api_url("https://api.example.com")
    assert not is_allowed_api_url("http://api.example.com") and not is_allowed_api_url("ftp://localhost")


def test_unreachable_cloud_database_falls_back_to_sqlite(make_user, monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgresql://u:p@127.0.0.1:1/db")
    reset_db_state()
    user = make_user()
    assert user.backend == "sqlite" and db_store.backend_status() == "fallback"
    stale = security.User(user.id, user.username, "A", "a@example.com", "analyst", 0, backend="postgres")
    with pytest.raises(BackendChanged):  # a cloud user id is never applied to the local database
        db_store.load_workspace(stale)


def test_backup_roundtrip_rotation_and_restore(make_user, monkeypatch, tmp_path):
    make_user()
    with pytest.raises(backup.BackupError):
        backup.create_backup()  # never unencrypted
    assert backup.backup_if_due() is None
    monkeypatch.setenv("BACKUP_ENCRYPTION_KEY", Fernet.generate_key().decode())
    monkeypatch.setenv("BACKUP_KEEP", "2")
    made = [backup.create_backup() for _ in range(3)]
    assert backup.list_backups() == [made[2], made[1]]
    assert b"alice" not in made[2].read_bytes()
    assert backup.backup_if_due() is None
    assert len(backup.read_backup(made[2])["tables"]["users"]) == 1
    restored = tmp_path / "restored.db"
    assert backup.restore_to_sqlite(made[2], restored)["users"] == 1
    with pytest.raises(backup.BackupError):
        backup.restore_to_sqlite(made[2], restored)
    monkeypatch.setenv("BACKUP_ENCRYPTION_KEY", Fernet.generate_key().decode())
    with pytest.raises(backup.BackupError):
        backup.read_backup(made[2])


def test_backup_is_not_taken_from_the_fallback_database(monkeypatch):
    monkeypatch.setenv("BACKUP_ENCRYPTION_KEY", Fernet.generate_key().decode())
    monkeypatch.setenv("DATABASE_URL", "postgresql://u:p@127.0.0.1:1/db")
    reset_db_state()
    with pytest.raises(backup.BackupError):
        backup.create_backup()
    assert backup.list_backups() == []
