"""The refresh script sends the recorded requests and rebuilds the extracts it was given,
tested offline with WDS-style responses rebuilt from the saved extracts."""
import json
import random
import shutil

from src import fetch_statcan as f, statcan


class FakeResponse:
    def __init__(self, body, status=200):
        self.body, self.status_code = body, status

    def json(self):
        return self.body

    def raise_for_status(self):
        if self.status_code != 200:
            raise RuntimeError(self.status_code)


class FakeWDS:
    """Answers like the WDS: results in shuffled order, FAILED for series that have no data."""

    def __init__(self, extracts, fail_first=False):
        self.data = {}
        for ex in extracts:
            for s in ex["series"]:
                self.data[(ex["product_id"], s["coordinate"])] = s
        self.release = {ex["product_id"]: ex["release_time"] for ex in extracts}
        self.calls, self.fail_first = [], fail_first

    def post(self, url, json, timeout):
        self.calls.append((url, json))
        if self.fail_first and len(self.calls) == 1:
            return FakeResponse(None, status=503)
        if url.endswith("getCubeMetadata"):
            return FakeResponse([{"status": "SUCCESS", "object": {"releaseTime": self.release[json[0]["productId"]]}}])
        out = []
        for item in json:
            s = self.data.get((item["productId"], item["coordinate"]))
            if s is None:
                out.append({"status": "FAILED", "object": "No data"})
                continue
            out.append({"status": "SUCCESS", "object": {
                "coordinate": item["coordinate"], "vectorId": s["vector_id"],
                "vectorDataPoint": [{"refPer": p["ref_period"], "value": p["value"], "symbolCode": p.get("symbol_code", 0),
                                     "statusCode": p.get("status_code", 0), "scalarFactorCode": p.get("scalar_factor_code", 0),
                                     "decimals": p.get("decimals")} for p in s["points"]]}})
        random.Random(len(self.calls)).shuffle(out)
        return FakeResponse(out)


def test_payloads_are_batched_and_padded():
    batches = f.payloads(36100113, [f"8.1.1.1.{i}" for i in range(1, 251)], 1)
    assert [len(b) for b in batches] == [100, 100, 50]
    assert batches[0][0] == {"productId": 36100113, "coordinate": "8.1.1.1.1.0.0.0.0.0", "latestN": 1}


def test_parse_matches_by_returned_coordinate_and_skips_failures():
    resp = [{"status": "FAILED", "object": "No data"},
            {"status": "SUCCESS", "object": {"coordinate": "9.2.1.1.0.0.0.0.0.0", "vectorId": 5,
                                             "vectorDataPoint": [{"refPer": "2026-10-01", "value": 1.5}]}}]
    s = f.parse(resp)
    assert len(s) == 1 and s[0]["coordinate"] == "9.2.1.1.0.0.0.0.0.0" and s[0]["points"][0]["value"] == 1.5


def test_refresh_rebuilds_the_saved_extracts(tmp_path, monkeypatch):
    monkeypatch.setattr(f.time, "sleep", lambda s: None)
    for name in statcan.EXTRACTS.values():
        shutil.copy(statcan.RAW / name, tmp_path / name)
    originals = {k: statcan.load_extract(k) for k in statcan.EXTRACTS}
    wds = FakeWDS(originals.values(), fail_first=True)
    f.refresh(tmp_path, session=wds, today="2026-12-12")
    for k, ex in originals.items():
        new = json.loads((tmp_path / statcan.EXTRACTS[k]).read_text())
        by_c = {s["coordinate"]: s for s in new["series"]}
        assert set(by_c) == {s["coordinate"] for s in ex["series"]}, k
        for s in ex["series"]:
            assert [p["value"] for p in by_c[s["coordinate"]]["points"]] == [p["value"] for p in s["points"]]
        assert sorted(new["requested_without_data"]) == sorted(ex["requested_without_data"])
        assert new["dimensions"] == ex["dimensions"] and new["retrieved"] == "2026-12-12"
    assert all(len(body) <= f.BATCH for url, body in wds.calls if url.endswith("Periods"))
