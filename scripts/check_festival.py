"""Проверка локального стенда через тот же API, что использует браузер."""

import argparse
from decimal import Decimal
import json
import os
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from uuid import uuid4


def request(base, path, method="GET", data=None, token=None, status=200):
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    body = json.dumps(data).encode() if data is not None else None
    try:
        with urlopen(Request(base + path, body, headers, method=method), timeout=10) as response:
            code, content = response.status, response.read()
    except HTTPError as error:
        code, content = error.code, error.read()
    if code != status:
        raise AssertionError(f"{method} {path.split('?')[0]}: ожидался {status}, получен {code}")
    return content if path == "/" else json.loads(content)


def check(base, password):
    assert b'id="event-count"' in request(base, "/")
    assert request(base, "/api/health")["status"] == "ok"
    events = request(base, "/api/events")
    assert {"running", "pullups", "pushups", "flexibility", "jumps", "plank", "chess"} <= {
        event["event"] for event in events
    }
    request(base, "/api/organizer/login", "POST", {"password": password + "!"}, status=401)
    token = request(base, "/api/organizer/login", "POST", {"password": password})["token"]
    request(base, "/api/organizer/session", token=token)
    registered = []
    marker = "Проверка " + uuid4().hex[:8]

    def register(discipline, name):
        query = urlencode({"name": f"{marker} {name}"})
        person = request(base, f"/api/events/{discipline}/register?{query}", "POST")
        registered.append(person["id"])
        return person["id"]

    def set_result(person_id, value, auth=token, status=200):
        return request(
            base, f"/api/participants/{person_id}/result", "PUT", {"value": value},
            token=auth, status=status,
        )

    def results(discipline, ids):
        return {
            row["id"]: (
                Decimal(str(row["value"])) if row["value"] is not None else None,
                row["place"], row["medal"],
            )
            for row in request(base, f"/api/events/{discipline}/results") if row["id"] in ids
        }

    try:
        a, b, c, d = [register("jumps", name) for name in ("А", "Б", "В", "Г")]
        assert request(base, f"/api/participants/{a}")["discipline"] == "jumps"
        set_result(a, 210, auth=None, status=401)
        set_result(a, 210, auth=token + "0", status=401)
        request(base, f"/api/participants/{a}", "DELETE", status=401)
        set_result(a, -1, status=422)
        set_result(a, "210.05", status=422)
        set_result(a, 210)
        set_result(b, 195)
        set_result(c, 195)
        jumps = results("jumps", {a, b, c, d})
        assert jumps[a][1] < jumps[b][1] == jumps[c][1]
        assert jumps[b][2] == jumps[c][2]
        assert jumps[d] == (None, None, None)
        set_result(d, 180)
        jumps = results("jumps", {b, c, d})
        assert jumps[d][1] >= jumps[c][1] + 2
        set_result(c, 220)
        jumps = results("jumps", {a, b, c})
        assert jumps[c][1] < jumps[a][1] < jumps[b][1]
        set_result(c, None)
        assert results("jumps", {c})[c] == (None, None, None)

        a, b = [register("running", name) for name in ("Д", "Е")]
        set_result(a, "720.50")
        set_result(b, "718.03")
        running = results("running", {a, b})
        assert running[b][0] == Decimal("718.03")
        assert running[b][1] < running[a][1]

        for discipline, valid, invalid in [
            ("pullups", 10, 10.5), ("pushups", 0, 1000), ("flexibility", "12.5", "12.51"),
            ("plank", "60.01", 0), ("chess", "5.5", "5.25"),
        ]:
            person_id = register(discipline, discipline)
            set_result(person_id, invalid, status=422)
            set_result(person_id, valid)
            assert results(discipline, {person_id})[person_id][0] == Decimal(str(valid))

        medals = {1: "Золото", 2: "Серебро", 3: "Бронза"}
        for discipline in ("jumps", "running"):
            ranking = request(base, f"/api/events/{discipline}/results")
            assert ranking[0]["medal"] == "Золото"
            assert all(row["medal"] == medals.get(row["place"]) for row in ranking)

        request(base, f"/api/participants/{b}", "DELETE", token=token)
        registered.remove(b)
        set_result(b, 100, status=404)
        assert b not in results("running", {b})
    finally:
        for person_id in reversed(registered):
            request(base, f"/api/participants/{person_id}", "DELETE", token=token)
    print("Сайт, регистрация, доступ организатора и результаты семи дисциплин проверены.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default="http://127.0.0.1:8080")
    args = parser.parse_args()
    check(args.url.rstrip("/"), os.environ["ORGANIZER_PASSWORD"])
