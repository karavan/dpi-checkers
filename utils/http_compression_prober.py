# Requirements: brotli, zstandard

import argparse
import requests
import urllib3
import zlib, brotli, zstandard as zstd

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

DECOMPRESSORS = {
    "gzip": lambda: (
        lambda d=zlib.decompressobj(16 + zlib.MAX_WBITS): (d.decompress, d.flush)
    )(),
    "deflate": lambda: (lambda d=zlib.decompressobj(): (d.decompress, d.flush))(),
    "br": lambda: (lambda d=brotli.Decompressor(): (d.process, lambda: b""))(),
    "zstd": lambda: (
        lambda d=zstd.ZstdDecompressor().decompressobj(): (d.decompress, d.flush)
    )(),
}


def probe_url(url, decompr, ua, min, chunk):
    net = 0
    out = bytearray()

    r = requests.get(
        url,
        headers={"Accept-Encoding": decompr, "User-Agent": ua},
        stream=True,
        allow_redirects=False,
        verify=False,
    )
    r.raw.decode_content = False

    if "Content-Encoding" not in r.headers:
        print(f"{decompr}: not supported by endpoint")
        return

    decompress, flush = DECOMPRESSORS[decompr]()

    while net < min or min == -1:
        b = r.raw.read(chunk)
        if not b:
            if min != -1:
                print(f"{decompr}: EOF before :min")
            break
        net += len(b)
        out += decompress(b)

    out += flush()
    print(f"{decompr}: compr={net} decompr={len(out)} (x{(len(out) / net):.2f})")


p = argparse.ArgumentParser(
    description="Tests the efficiency of various compression options for a given HTTP endpoint with incoming traffic limit option."
)
p.add_argument("--url", metavar=":url", required=True, help="endpoint url")

p.add_argument(
    "--ua",
    metavar=":url",
    help="user-agent (def: google chrome)",
    default="Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/144.0.0.0 Safari/537.36",
)

p.add_argument(
    "--min",
    metavar=":min",
    type=int,
    default=16 * 1024,
    help="minimum compressed data in bytes (no limit if -1; def: 16KB)",
)

p.add_argument(
    "--chunk",
    metavar=":chunk",
    type=int,
    default=1024,
    help="chunk size in http stream (def: 1KB)",
)

a = p.parse_args()
for decompr in ("gzip", "deflate", "br", "zstd"):
    probe_url(a.url, decompr, a.ua, a.min, a.chunk)
