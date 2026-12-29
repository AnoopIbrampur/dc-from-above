import math
import re
import threading
from collections import Counter
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import numpy as np
import pandas as pd
import pytest
import rasterio
from rasterio.transform import from_origin
from rasterio.windows import from_bounds

from dcfa import s2


def test_indices_on_known_values():
    d = s2.indices(pd.DataFrame([{"B02": 0.1, "B03": 0.1, "B04": 0.1, "B08": 0.3,
                                  "B11": 0.2, "B12": 0.1}]))
    assert math.isclose(d.ndvi[0], 0.5)
    assert math.isclose(d.ndbi[0], -0.2)
    assert math.isclose(d.bsi[0], -0.1 / 0.7)
    assert math.isclose(d.bright[0], 0.1)


def test_offset_by_processing_baseline():
    assert s2._offset({"properties": {"s2:processing_baseline": "05.10"}}) == 1000
    assert s2._offset({"properties": {"s2:processing_baseline": "02.12"}}) == 0


def test_months_are_complete_only():
    from datetime import date
    m = s2.months("2017-01", date(2017, 4, 1))
    assert m == ["2017-01", "2017-02", "2017-03"]


@pytest.mark.parametrize("res", [10, 20])
def test_the_local_copy_reads_exactly_like_the_file(tmp_path, res):
    """Boxes inside one block, across blocks, at the image edge and partly outside give the same pixels."""
    n = 1100
    data = np.random.default_rng(res).integers(1, 9000, (n, n)).astype("uint16")
    path, tr = tmp_path / "band.tif", from_origin(300_000, 4_300_000, res, res)
    with rasterio.open(path, "w", driver="GTiff", width=n, height=n, count=1, dtype="uint16", crs="EPSG:32618",
                       transform=tr, tiled=True, blockxsize=256, blockysize=256, compress="deflate") as f:
        f.write(data, 1)
    e = 300_000 + n * res
    boxes = [(300_410, 4_299_010, 300_630, 4_299_250), (302_500, 4_297_300, 302_710, 4_297_570),
             (e - 130, 4_299_000, e, 4_299_110), (299_950, 4_299_900, 300_090, 4_300_040), (300_010, 4_298_010, 300_020, 4_298_020)]
    mem = s2.local_copy(str(path), boxes)
    with rasterio.open(path) as a, mem.open() as b:
        assert 0 < len(s2.needed_blocks(a, boxes)) < 25
        for x0, y0, x1, y1 in boxes:
            shape = (round((y1 - y0) / 10), round((x1 - x0) / 10))
            got = [f.read(1, window=from_bounds(x0, y0, x1, y1, f.transform), out_shape=shape, boundless=True,
                          fill_value=0) for f in (a, b)]
            assert np.array_equal(*got) and got[0].any()


@pytest.fixture
def flaky(tmp_path):
    """A local file server that cuts off the first `cuts` answers to each request for pixel data."""
    data = np.random.default_rng(3).integers(1, 9000, (1024, 1024)).astype("uint16")
    path = tmp_path / "band.tif"
    with rasterio.open(path, "w", driver="GTiff", width=1024, height=1024, count=1, dtype="uint16", crs="EPSG:32618",
                       transform=from_origin(0, 10_240, 10, 10), tiled=True, blockxsize=256, blockysize=256,
                       compress="deflate") as f:
        f.write(data, 1)
    raw, seen, state = path.read_bytes(), Counter(), {"cuts": 0}

    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, *_):
            pass

        def answer(self, body: bool):
            m = re.match(r"bytes=(\d+)-(\d+)", self.headers.get("Range", ""))
            a, b = (int(m[1]), min(int(m[2]), len(raw) - 1)) if m else (0, len(raw) - 1)
            part = raw[a:b + 1]
            self.send_response(206 if m else 200)
            self.send_header("Content-Length", str(len(part)))
            if m:
                self.send_header("Content-Range", f"bytes {a}-{b}/{len(raw)}")
            self.end_headers()
            if body:
                seen[a] += 1
                cut = a > 20_000 and seen[a] <= state["cuts"]
                self.wfile.write(part[:len(part) // 2] if cut else part)
                self.close_connection = cut

        def do_HEAD(self):
            self.answer(False)

        def do_GET(self):
            self.answer(True)

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_port}/{tmp_path.name}.tif", data, state
    server.shutdown()


def test_a_cut_off_block_is_read_again_and_matches(flaky):
    url, data, state = flaky
    state["cuts"] = 1
    with s2.local_copy(url, [(0, 0, 10_240, 10_240)], wait=0) as mem, mem.open() as got:
        assert np.array_equal(got.read(1), data)


def test_a_block_that_always_fails_raises(flaky):
    url, _, state = flaky
    state["cuts"] = 10**6
    with pytest.raises(rasterio.errors.RasterioIOError):
        s2.local_copy(url, [(0, 0, 10_240, 10_240)], wait=0)
