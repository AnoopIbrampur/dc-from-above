"""The blind audit: nothing leaks before the blind answers close, and the settled labels follow the rules."""

import csv
import json
import threading
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer

import pytest
from shapely.geometry import box

from dcfa import audit_app, audit_result, audit_views


def site(i, label, group="low", confidence="high", kind="outline", size=100):
    return {"site_id": f"T{i:04d}", "label": label, "status": "built", "confidence": confidence, "tells": "2" if label == "dc" else "0",
            "note": f"secret note {i}", "group": group, "kind": kind, "geom": box(0, 0, size, size)}


@pytest.fixture
def sites():
    return [site(1, "dc", "dc"), site(2, "warehouse"), site(3, "other", "random"), site(4, "cant_tell", "cant_tell")]


@pytest.fixture
def a(sites, tmp_path):
    state = audit_app.Audit(sites, tmp_path / "answers.json")
    state.start()
    return state


def answer_all(a, labels):
    for label in labels:
        a.answer(a.state()["item"]["n"], label, ["cooling", "no_docks"] if label == "dc" else [])


def test_the_page_never_gets_an_id_label_or_note_while_blind(a, sites):
    while a.stage() == "blind":
        sent = json.dumps(a.state())
        assert "secret" not in sent and "first" not in sent
        assert not any(s["site_id"] in sent for s in sites)
        a.answer(a.state()["item"]["n"], "not_sure", [])
    assert "first" not in a.state()


def test_only_differences_come_back_and_not_sure_is_not_one(a):
    answer_all(a, ["dc", "dc", "not_sure", "other"])
    assert a.stage() == "closing"
    a.close_blind()
    state = a.state()
    assert (state["stage"], state["total"], state["item"]["n"], state["first"]["label"]) == ("second", 2, 1, "warehouse")
    a.answer(1, "warehouse", [])
    assert a.state()["item"]["n"] == 3
    a.answer(3, "other", [])
    assert a.stage() == "done"


def test_a_data_center_needs_two_signs(a):
    with pytest.raises(audit_app.BadAnswer):
        a.answer(0, "dc", ["cooling"])
    with pytest.raises(audit_app.BadAnswer):
        a.answer(0, "dc", ["cooling", "cooling"])
    assert a.state()["done"] == 0


def test_answers_survive_a_restart_and_cannot_be_given_out_of_turn(a, sites, tmp_path):
    a.answer(0, "other", [])
    again = audit_app.Audit(sites, tmp_path / "answers.json")
    assert again.state()["item"]["n"] == 1
    with pytest.raises(audit_app.BadAnswer):
        again.answer(0, "dc", ["cooling", "no_docks"])


def test_undo_works_until_the_first_labels_are_shown(a):
    answer_all(a, ["other"] * 4)
    a.undo()
    assert a.state()["item"]["n"] == 3
    a.answer(3, "other", [])
    a.close_blind()
    a.undo()
    assert len(a.data["blind"]) == 4  # nothing to undo in the second look yet and blind answers are fixed


def test_a_store_from_another_audit_is_refused(sites, tmp_path):
    p = tmp_path / "answers.json"
    p.write_text(json.dumps({"started": "x", "blind_closed": None, "blind": {"T9999": {"label": "dc"}}, "final": {}}))
    with pytest.raises(audit_app.BadAnswer):
        audit_app.Audit(sites, p)


B = lambda label, tells=(): {"label": label, "tells": list(tells)}


@pytest.mark.parametrize("first, blind, final, label, confidence, source", [
    ("dc", B("dc", ["cooling", "no_docks"]), None, "dc", "high", "both"),
    ("dc", B("not_sure"), None, "dc", "low", "v1, auditor not sure"),
    ("cant_tell", B("not_sure"), None, "cant_tell", "low", "v1, auditor not sure"),
    ("dc", B("other"), B("dc", ["cooling", "no_docks"]), "dc", "low", "v1, after a second look"),
    ("dc", B("other"), B("not_sure"), "dc", "low", "v1, after a second look"),
    ("dc", B("other"), B("warehouse"), "warehouse", "low", "auditor"),
    ("other", B("dc", ["cooling", "no_docks"]), B("dc", ["cooling", "generators"]), "dc", "low", "auditor"),
])
def test_how_a_site_is_settled(first, blind, final, label, confidence, source):
    row = audit_result.settle(site(1, first), blind, final)
    assert (row["label"], row["confidence"], row["source"]) == (label, confidence, source)
    assert (int(row["tells"]) >= 2) == (label == "dc")
    assert "," not in row["note"]


def test_a_missing_final_answer_stops_everything(sites):
    with pytest.raises(audit_result.NotFinished):
        audit_result.settle(site(1, "dc"), B("other"), None)
    with pytest.raises(audit_result.NotFinished):
        audit_result.settle_all(sites, {"blind_closed": None, "blind": {}, "final": {}})


def test_version_2_keeps_every_site_and_version_1_is_untouched(a, sites, tmp_path):
    answer_all(a, ["dc", "warehouse", "dc", "not_sure"])
    a.close_blind()
    a.answer(2, "dc", ["generators", "no_docks"])
    v1 = tmp_path / "v1.csv"
    rows = [[s[k] for k in audit_result.HEADER[:-1]] for s in [*sites, site(5, "other")]]
    v1.write_text("\n".join([",".join(audit_result.HEADER[:-1]), *(",".join(r) for r in rows)]) + "\n")
    before = v1.read_text()
    got = audit_result.write(sites, a.data, v1, tmp_path / "v2.csv", tmp_path / "s.csv", tmp_path / "o.json")
    assert v1.read_text() == before
    v2 = list(csv.DictReader((tmp_path / "v2.csv").open()))
    assert [(r["site_id"], r["label"], r["source"]) for r in v2] == [
        ("T0001", "dc", "both"), ("T0002", "warehouse", "both"), ("T0003", "dc", "auditor"),
        ("T0004", "cant_tell", "v1, auditor not sure"), ("T0005", "other", "v1, not audited")]
    assert got["random_sites_that_became_dc"] == 1
    assert got["agreement"]["all"] == {"sites": 4, "not_sure": 1, "answered": 3, "same": 2, "kappa": 0.5}


def test_kappa_by_hand():
    assert audit_result.kappa([("a", "a"), ("a", "b"), ("b", "b"), ("b", "b")]) == pytest.approx(0.5)
    assert audit_result.kappa([("a", "a")]) is None


def test_the_real_list_covers_the_packet_and_the_swept_sites():
    rows = audit_views.sites()
    ids = [r["site_id"] for r in rows]
    assert len(ids) == len(set(ids)) == 135
    assert [r["site_id"] for r in audit_views.sites()] == ids  # same order every time
    assert sum(r["group"] == "swept" for r in rows) == 9
    assert sum(r["group"] == "warehouse" for r in rows) == 27
    first = next(r for r in rows if r["site_id"] == "S0001")
    assert first["label"] == "dc" and first["kind"] == "outline"


def test_the_server_answers_only_this_computer(a):
    server = ThreadingHTTPServer(("127.0.0.1", 0), None)
    port = server.server_address[1]
    server.RequestHandlerClass = audit_app.handler(a, port)
    threading.Thread(target=server.serve_forever, daemon=True).start()

    def call(path, body=None, **headers):
        req = urllib.request.Request(f"http://127.0.0.1:{port}{path}", data=body,
                                     headers={"Content-Type": "application/json", **headers})
        try:
            with urllib.request.urlopen(req) as r:
                return r.status, r.read()
        except urllib.error.HTTPError as err:
            return err.code, err.read()

    try:
        assert call("/state")[0] == 200
        assert call("/state", Host="evil.example")[0] == 403
        assert call("/undo", b"{}", Origin="https://evil.example")[0] == 403
        assert call("/answer", b"not json")[0] == 400
        assert call("/answer", b'{"n": 0, "label": "dc", "tells": ["cooling"]}')[0] == 400
        assert call("/photo?n=999&view=close")[0] == 404
        assert call("/photo?n=0&view=../../x")[0] == 404
        status, body = call("/answer", b'{"n": 0, "label": "other"}')
        assert status == 200 and json.loads(body)["done"] == 1
    finally:
        server.shutdown()
        server.server_close()
