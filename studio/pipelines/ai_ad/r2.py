"""Temporary public links for lip-sync inputs: upload to a Cloudflare R2 bucket, hand out a presigned GET URL (1 h).

OmniHuman (Magnific) only takes public image_url / audio_url, and Magnific has no upload endpoint, so files go to R2.
Credentials: ~/.r2_key, JSON {"account_id", "access_key_id", "secret_access_key", "bucket"}. Never printed.
Every upload is listed in <workdir>/work/analysis/r2_uploads.txt; `cleanup` deletes them all (run it at the end of a job).
SigV4 query signing in stdlib (region "auto", service "s3"). Uploading/deleting on R2 costs nothing worth tracking.

usage:
  python3 r2.py put <workdir> <file>     prints the presigned GET URL
  python3 r2.py cleanup <workdir>        deletes every object this job uploaded
  python3 r2.py selftest <workdir>       PUT a tiny text file, GET it back without auth, DELETE it
"""
import datetime, hashlib, hmac, json, os, secrets, sys, urllib.parse, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from magnific import dry_run  # noqa: E402

TYPES = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp", ".wav": "audio/wav",
         ".mp3": "audio/mpeg", ".m4a": "audio/mp4", ".mp4": "video/mp4", ".txt": "text/plain"}


def _cfg():
    p = os.path.expanduser("~/.r2_key")
    if not os.path.exists(p):
        raise SystemExit("~/.r2_key is missing: ask the editor for the R2 bucket details (account_id, access_key_id, "
                         "secret_access_key, bucket) and save them there as JSON (chmod 600)")
    c = json.load(open(p))
    for k in ("account_id", "access_key_id", "secret_access_key", "bucket"):
        if not c.get(k):
            raise SystemExit(f"~/.r2_key has no {k}")
    return c


def _q(s, safe="~"):
    return urllib.parse.quote(s, safe=safe)


def _sign(method, host, path, region, access, secret, now, expires):
    amz_date, day = now.strftime("%Y%m%dT%H%M%SZ"), now.strftime("%Y%m%d")
    scope = f"{day}/{region}/s3/aws4_request"
    params = {"X-Amz-Algorithm": "AWS4-HMAC-SHA256", "X-Amz-Credential": f"{access}/{scope}",
              "X-Amz-Date": amz_date, "X-Amz-Expires": str(expires), "X-Amz-SignedHeaders": "host"}
    query = "&".join(f"{_q(k)}={_q(v)}" for k, v in sorted(params.items()))
    canon = "\n".join([method, path, query, f"host:{host}\n", "host", "UNSIGNED-PAYLOAD"])
    to_sign = "\n".join(["AWS4-HMAC-SHA256", amz_date, scope, hashlib.sha256(canon.encode()).hexdigest()])
    k = ("AWS4" + secret).encode()
    for part in (day, region, "s3", "aws4_request"):
        k = hmac.new(k, part.encode(), hashlib.sha256).digest()
    sig = hmac.new(k, to_sign.encode(), hashlib.sha256).hexdigest()
    return f"https://{host}{path}?{query}&X-Amz-Signature={sig}"


def presign(method, key, expires=3600, c=None):
    """SigV4 presigned URL for one object (GET / PUT / DELETE), path-style on the R2 S3 endpoint."""
    c = c or _cfg()
    host = f"{c['account_id']}.r2.cloudflarestorage.com"
    path = "/" + _q(c["bucket"]) + "/" + _q(key, safe="~/")
    now = datetime.datetime.now(datetime.timezone.utc)
    return _sign(method, host, path, "auto", c["access_key_id"], c["secret_access_key"], now, expires)


def _log(workdir):
    p = os.path.join(workdir, "work", "analysis", "r2_uploads.txt")
    os.makedirs(os.path.dirname(p), exist_ok=True)
    return p


def upload(workdir, file, expires=3600):
    """Upload a local file; returns a presigned GET URL valid for `expires` seconds."""
    name = os.path.basename(file)
    if dry_run():
        return f"dry://r2/{name}"
    c = _cfg()
    job = "".join(ch if ch.isalnum() or ch in "-_" else "-" for ch in os.path.basename(os.path.abspath(workdir)))[:40]
    key = f"ai_ad/{job}/{secrets.token_hex(8)}_{name}"
    data = open(file, "rb").read()
    req = urllib.request.Request(presign("PUT", key, 900, c), data=data, method="PUT",
                                 headers={"Content-Type": TYPES.get(os.path.splitext(name)[1].lower(), "application/octet-stream")})
    urllib.request.urlopen(req, timeout=300).read()
    with open(_log(workdir), "a") as f:
        f.write(key + "\n")
    return presign("GET", key, expires, c)


def cleanup(workdir):
    p = _log(workdir)
    keys = [k.strip() for k in open(p)] if os.path.exists(p) else []
    if dry_run() or not keys:
        print(f"r2 cleanup: {len(keys)} object(s)" + (" [dry]" if dry_run() else ""))
        return
    c, left = _cfg(), []
    for k in filter(None, keys):
        try:
            urllib.request.urlopen(urllib.request.Request(presign("DELETE", k, 300, c), method="DELETE"), timeout=60).read()
        except Exception as e:  # noqa: BLE001 - keep the key listed so a later cleanup can retry (deletes are free)
            print(f"r2 delete failed for {k}: {e}", file=sys.stderr)
            left.append(k)
    open(p, "w").write("".join(k + "\n" for k in left))
    print(f"r2 cleanup: deleted {len(keys) - len(left)}, left {len(left)}")


def selftest(workdir):
    tmp = os.path.join(workdir, "work", "analysis", "r2_selftest.txt")
    os.makedirs(os.path.dirname(tmp), exist_ok=True)
    open(tmp, "w").write("reel studio r2 selftest\n")
    url = upload(workdir, tmp, 300)
    body = urllib.request.urlopen(url, timeout=60).read().decode()
    print("GET without auth:", "ok" if "selftest" in body else f"unexpected body {body[:80]!r}")
    cleanup(workdir)
    os.remove(tmp)


if __name__ == "__main__":
    if len(sys.argv) < 3:
        raise SystemExit(__doc__)
    cmd, wd = sys.argv[1], os.path.abspath(sys.argv[2])
    if cmd == "put":
        print(upload(wd, sys.argv[3]))
    elif cmd == "cleanup":
        cleanup(wd)
    elif cmd == "selftest":
        selftest(wd)
    else:
        raise SystemExit(__doc__)
