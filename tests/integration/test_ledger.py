import os
import time
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from functools import partial
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr

from app.core.config import Settings
from app.core.errors import AppError
from app.main import create_app
from app.modules.ledger.schemas import Login
from tests.conftest import Token

API = "/api/v1"
TEST_URL = "mysql+asyncmy://unused@127.0.0.1:1/unavailable"
ADMIN = {"username": "ledger-test", "password": "isolated-test-passphrase"}
LOGIN_PATH = f"{API}/auth/login"

pytestmark = pytest.mark.ledger_integration
pytest.importorskip("asyncmy")
pytest.importorskip("argon2")


def app_settings(url: str) -> Settings:
    return Settings(_env_file=None, app_env="testing", database_url=url)


@pytest.fixture
def ledger_client() -> Iterator[TestClient]:
    url = os.environ.get("TEST_LEDGER_DATABASE_URL")
    if not url:
        pytest.skip("Set TEST_LEDGER_DATABASE_URL to a migrated MariaDB test database")
    app = create_app(app_settings(url))
    with TestClient(app) as client:
        assert client.portal is not None
        admin = Login(username=ADMIN["username"], password=SecretStr(ADMIN["password"]))
        provision = app.state.runtime.http_tokens.provision
        try:
            client.portal.call(partial(provision, admin, reset=False))
        except AppError as error:
            assert error.code == "admin_exists"
            client.portal.call(partial(provision, admin, reset=True))
        response = client.post(LOGIN_PATH, json=ADMIN)
        assert response.status_code == 200, response.text
        client.headers["Authorization"] = f"Bearer {response.json()['access_token']}"
        yield client


def test_ledger_auth_and_unavailable_database(token: Token) -> None:
    app = create_app(app_settings(TEST_URL))
    paths = app.openapi()["paths"]
    assert f"{API}/tasks" not in paths
    assert paths[f"{API}/clients"]["get"]["security"] == [{"HTTPBearer": []}]
    assert "security" not in paths[LOGIN_PATH]["post"]
    with TestClient(app) as client:
        assert client.get(f"{API}/clients").status_code == 401
        assert (
            client.get(
                f"{API}/clients", headers={"Authorization": f"Bearer {token()}"}
            ).status_code
            == 401
        )
        unavailable = client.post(LOGIN_PATH, json=ADMIN)
        assert unavailable.status_code == 503
        assert unavailable.json()["code"] == "auth_unavailable"
        assert "127.0.0.1" not in unavailable.text
        assert ADMIN["password"] not in unavailable.text
        assert client.get("/health/ready").status_code == 503


def test_local_session_login_logout_and_reset(
    ledger_client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    client = ledger_client
    assert client.get(f"{API}/auth/me").json()["subject"] == ADMIN["username"]
    wrong = client.post(LOGIN_PATH, json={**ADMIN, "password": "wrong"})
    unknown = client.post(LOGIN_PATH, json={**ADMIN, "username": "missing"})
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json()["detail"] == unknown.json()["detail"]
    invalid = client.get(f"{API}/clients", headers={"Authorization": "Bearer invalid"})
    assert invalid.status_code == 401
    assert client.post(f"{API}/auth/logout").status_code == 204
    assert client.get(f"{API}/clients").status_code == 401
    login = client.post(LOGIN_PATH, json=ADMIN)
    assert login.json()["expires_in"] == 3600
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
    assert client.get(f"{API}/clients", headers=headers).status_code == 200
    with monkeypatch.context() as patch:
        patch.setattr(
            "app.modules.ledger.auth.time",
            SimpleNamespace(time=lambda: time.time() + 3700),
        )
        assert client.get(f"{API}/clients", headers=headers).status_code == 401
    app = client.app
    assert client.portal is not None
    data = Login(username=ADMIN["username"], password=SecretStr(ADMIN["password"]))
    client.portal.call(
        partial(app.state.runtime.http_tokens.provision, data, reset=True)
    )
    assert client.get(f"{API}/clients", headers=headers).status_code == 401


def test_login_attempts_are_limited(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        "app.core.middleware.time",
        SimpleNamespace(monotonic=lambda: 180, perf_counter=time.perf_counter),
    )
    with TestClient(create_app(app_settings(TEST_URL))) as client:
        for _ in range(10):
            assert client.post(LOGIN_PATH, json={}).status_code == 422
        assert client.post(LOGIN_PATH, json={}).status_code == 429


def test_balances_follow_signed_movements_and_client_scope(
    ledger_client: TestClient,
) -> None:
    client = ledger_client
    alice_response = client.post(
        f"{API}/clients", json={"first_name": "Ana", "last_name": "Pérez"}
    )
    assert alice_response.status_code == 201, alice_response.text
    alice = alice_response.json()["id"]
    bob = client.post(
        f"{API}/clients", json={"first_name": "Luis", "last_name": "Pérez"}
    ).json()["id"]
    alice_path = f"{API}/clients/{alice}"
    bob_path = f"{API}/clients/{bob}"
    assert client.get(f"{alice_path}/balance").json()["balance"] == "0.00"
    assert (
        client.patch(alice_path, json={"phone": "+51 555 0100"}).json()["phone"]
        == "+51 555 0100"
    )
    assert client.get(alice_path).json()["last_name"] == "Pérez"
    clients = client.get(f"{API}/clients", params={"limit": 1}).json()
    assert clients["items"][0]["first_name"] == "Luis"
    assert clients["next_before_id"] == bob

    first_account = client.post(
        f"{alice_path}/accounts", json={"initial_amount": "-10.00"}
    )
    assert first_account.status_code == 201, first_account.text
    assert first_account.json()["balance"] == "-10.00"
    first = f"{API}/accounts/{first_account.json()['id']}"
    second_id = client.post(f"{alice_path}/accounts", json={}).json()["id"]
    second = f"{API}/accounts/{second_id}"
    separate = (
        f"{API}/accounts/{client.post(f'{bob_path}/accounts', json={}).json()['id']}"
    )
    assert client.get(f"{API}/accounts", params={"limit": 1}).json()["next_before_id"]
    assert len(client.get(f"{alice_path}/accounts").json()["items"]) == 2
    assert (
        client.patch(second, json={"initial_amount": "0.10"}).json()["balance"]
        == "0.10"
    )

    negative = client.post(
        f"{first}/inputs", json={"input_amount": "-100.30", "input_desc": "Encargo"}
    )
    assert negative.status_code == 201, negative.text
    positive = client.post(f"{second}/inputs", json={"input_amount": "25.20"})
    assert positive.status_code == 201, positive.text
    unrelated = client.post(
        f"{separate}/inputs", json={"input_amount": "500.00"}
    ).json()["id"]
    debit_id, credit_id = negative.json()["id"], positive.json()["id"]
    debit, credit = f"{API}/inputs/{debit_id}", f"{API}/inputs/{credit_id}"
    assert client.get(debit).json()["input_amount"] == "-100.30"
    assert client.get(first).json()["balance"] == "-110.30"
    assert client.get(f"{alice_path}/balance").json()["balance"] == "-85.00"
    history = client.get(f"{alice_path}/inputs", params={"limit": 1}).json()
    assert [item["id"] for item in history["items"]] == [credit_id]
    assert history["next_before_id"] == credit_id
    older = client.get(f"{alice_path}/inputs", params={"before_id": credit_id}).json()
    assert [item["id"] for item in older["items"]] == [debit_id]
    assert older["next_before_id"] is None
    assert [item["id"] for item in client.get(f"{first}/inputs").json()["items"]] == [
        debit_id
    ]

    assert client.delete(first).status_code == 409
    assert client.delete(alice_path).status_code == 409
    assert (
        client.patch(debit, json={"input_amount": "11.00", "input_desc": None}).json()[
            "input_amount"
        ]
        == "11.00"
    )
    assert client.get(f"{alice_path}/balance").json()["balance"] == "26.30"
    assert client.delete(credit).status_code == 204
    assert client.get(credit).status_code == 404
    assert client.get(f"{alice_path}/balance").json()["balance"] == "1.10"
    for path in (
        debit,
        first,
        second,
        alice_path,
        f"{API}/inputs/{unrelated}",
        separate,
        bob_path,
    ):
        assert client.delete(path).status_code == 204
    assert client.get(f"{alice_path}/inputs").status_code == 404


def test_ledger_rejects_invalid_amounts_and_reassignment(
    ledger_client: TestClient,
) -> None:
    client = ledger_client
    owner = client.post(
        f"{API}/clients", json={"first_name": "C", "last_name": "D"}
    ).json()["id"]
    account = client.post(f"{API}/clients/{owner}/accounts", json={}).json()["id"]
    path = f"{API}/accounts/{account}"
    for invalid in ("0", "-0.00", "1.001", "-1000000.00", "NaN", True):
        response = client.post(f"{path}/inputs", json={"input_amount": invalid})
        assert response.status_code == 422, response.text
    assert (
        client.post(
            f"{path}/inputs", json={"input_amount": 2, "account_id": account}
        ).status_code
        == 422
    )
    assert client.patch(path, json={"client_id": owner}).status_code == 422
    assert client.patch(path, json={"initial_amount": None}).status_code == 422
    assert client.patch(path, json={}).status_code == 422
    assert client.get(f"{API}/accounts", params={"limit": 101}).status_code == 422
    assert client.get(f"{path}/inputs").json()["items"] == []
    assert client.delete(path).status_code == 204
    assert (
        client.post(f"{path}/inputs", json={"input_amount": "1.00"}).status_code == 404
    )
    assert client.delete(f"{API}/clients/{owner}").status_code == 204


def test_movement_creation_and_account_deletion_are_consistent(
    ledger_client: TestClient,
) -> None:
    client = ledger_client
    owner = client.post(
        f"{API}/clients", json={"first_name": "Race", "last_name": "Test"}
    ).json()["id"]
    client_path = f"{API}/clients/{owner}"
    account = client.post(f"{client_path}/accounts", json={}).json()["id"]
    path = f"{API}/accounts/{account}"
    with ThreadPoolExecutor(max_workers=2) as workers:
        insert = workers.submit(
            client.post, f"{path}/inputs", json={"input_amount": "-1.00"}
        )
        remove = workers.submit(client.delete, path)
        created, deleted = insert.result(), remove.result()

    assert (created.status_code, deleted.status_code) in {(201, 409), (404, 204)}
    if created.status_code == 201:
        assert client.get(path).json()["balance"] == "-1.00"
        assert client.delete(f"{API}/inputs/{created.json()['id']}").status_code == 204
        assert client.delete(path).status_code == 204
    assert client.delete(client_path).status_code == 204
