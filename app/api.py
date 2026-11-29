import hmac
import logging
import os
from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager

from dotenv import load_dotenv
from fastapi import Depends, FastAPI, HTTPException, Path, Query, Request, Security
from fastapi.security import APIKeyHeader

from app.db import Store, make_engine
from app.jobs import run_scan
from app.ratelimit import RateLimiter, client_ip
from app.schemas import ScanCreated, ScanDetail, ScanRequest, ScanSummary
from app.security import UnsafeTarget, check_target

log = logging.getLogger("api")
MIN_KEY_LEN = 16


def create_app(store: Store | None = None, api_key: str | None = None, runner=run_scan,
               workers: int | None = None, scan_limit: int | None = None,
               auth_fail_limit: int | None = None) -> FastAPI:
    load_dotenv()
    key = api_key if api_key is not None else os.getenv("API_KEY", "")
    if len(key) < MIN_KEY_LEN:
        raise RuntimeError(f"API_KEY must be set in .env and be at least {MIN_KEY_LEN} characters")
    pool_size = workers or int(os.getenv("MAX_CONCURRENT_SCANS", "2"))
    # Per client IP and minute; 0 disables. Failed-key attempts are limited so the key cannot be guessed quickly.
    scans_per_min = scan_limit if scan_limit is not None else int(os.getenv("RATE_LIMIT_SCANS_PER_MIN", "10"))
    fails_per_min = (auth_fail_limit if auth_fail_limit is not None
                     else int(os.getenv("RATE_LIMIT_AUTH_FAILS_PER_MIN", "20")))
    scan_limiter, auth_limiter = RateLimiter(scans_per_min), RateLimiter(fails_per_min)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        app.state.store = store or Store(make_engine())
        app.state.store.check_schema()
        n = app.state.store.fail_interrupted()
        if n:
            log.warning("marked %d interrupted scan(s) as failed", n)
        app.state.pool = ThreadPoolExecutor(max_workers=pool_size, thread_name_prefix="scan")
        yield
        app.state.pool.shutdown(wait=False, cancel_futures=True)

    api = FastAPI(title="dpdp-audit", lifespan=lifespan)
    header = APIKeyHeader(name="X-API-Key", auto_error=False)

    def too_many(message: str, wait: int) -> HTTPException:
        return HTTPException(status_code=429, detail=message, headers={"Retry-After": str(wait)})

    def auth(request: Request, value: str | None = Security(header)) -> None:
        ip = client_ip(request)
        wait = auth_limiter.check(ip)
        if wait:
            raise too_many("too many failed authentication attempts; try again later", wait)
        if not value or not hmac.compare_digest(value.encode(), key.encode()):
            auth_limiter.record(ip)
            raise HTTPException(status_code=401, detail="invalid or missing API key")

    def limit_scans(request: Request) -> None:
        wait = scan_limiter.hit(client_ip(request))
        if wait:
            raise too_many("too many scan requests; slow down", wait)

    @api.get("/health")
    def health():
        return {"status": "ok"}

    @api.post("/scans", status_code=202, response_model=ScanCreated,
              dependencies=[Depends(auth), Depends(limit_scans)])
    def create_scan(req: ScanRequest, request: Request):
        try:
            check_target(req.url)
        except UnsafeTarget as e:
            raise HTTPException(status_code=400, detail=f"refused: {e}")
        st: Store = request.app.state.store
        sid = st.create_scan(req.url, req.model_dump(mode="json", exclude={"url"}))
        request.app.state.pool.submit(runner, st, sid, req)
        return ScanCreated(id=sid, status="queued")

    @api.get("/scans", response_model=list[ScanSummary], dependencies=[Depends(auth)])
    def list_scans(request: Request, limit: int = Query(50, ge=1, le=200)):
        return [ScanSummary.model_validate(r) for r in request.app.state.store.list(limit)]

    @api.get("/scans/{scan_id}", response_model=ScanDetail, dependencies=[Depends(auth)])
    def get_scan(request: Request, scan_id: str = Path(max_length=32, pattern="^[a-f0-9]+$")):
        rec = request.app.state.store.get(scan_id)
        if rec is None:
            raise HTTPException(status_code=404, detail="scan not found")
        return ScanDetail.model_validate(rec)

    return api