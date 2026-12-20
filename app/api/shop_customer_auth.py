"""Isolated P3 Shop customer OAuth router.

Mounted independently in app/main.py so learner PWA routes and analytics remain untouched.
"""

from __future__ import annotations

import hashlib
import json

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse, RedirectResponse

from app.services.pwa_auth_service import PWA_SESSION_COOKIE, PwaAuthError, PwaAuthService

_NO_STORE = {"Cache-Control": "no-store", "Pragma": "no-cache"}


def create_shop_customer_router(*, session_factory, settings_obj) -> APIRouter:
    """Parent customer issuer; independent from all learner/admin/P7 routes."""
    import base64
    from app.services.shop_customer_auth_service import ShopCustomerIssuer, SHOP_ACCOUNT_COOKIE, SHOP_LOGIN_COOKIE, SHOP_ACCOUNT_TTL
    from app.services.shared_principal_service import PrincipalError
    from app.services.oidc_verifier import OidcVerificationError
    router = APIRouter(tags=["shop-customer-auth"])

    def error(exc):
        return JSONResponse({"error": getattr(exc,"code","invalid_grant")},
            status_code=getattr(exc,"status_code",401),headers=_NO_STORE)

    def query(request):
        if len(request.url.query)>4096 or any(len(request.query_params.getlist(k)) != 1 for k in request.query_params):
            raise PwaAuthError("invalid_request",status_code=400)
        return dict(request.query_params)

    def cookie(response, name, value, age):
        response.set_cookie(name,value,max_age=age,path="/",secure=True,httponly=True,samesite="lax")

    @router.get("/.well-known/jwks.json")
    async def shop_jwks():
        try:
            async with session_factory() as db:
                return JSONResponse(ShopCustomerIssuer(db,settings_obj).jwks(),headers=_NO_STORE)
        except PwaAuthError as exc:
            return error(exc)

    @router.get("/oauth/authorize")
    async def shop_authorize(request: Request):
        try:
            async with session_factory() as db:
                svc = ShopCustomerIssuer(db,settings_obj)
                values = svc.validate_authorization(query(request))
                account_cookie = request.cookies.get(SHOP_ACCOUNT_COOKIE)
                new_cookie = None
                if not account_cookie and request.cookies.get(PWA_SESSION_COOKIE):
                    user,_ = await PwaAuthService(db,settings_obj).actor(request.cookies[PWA_SESSION_COOKIE])
                    principal = await svc.principals.for_learner(user.id)
                    account_cookie = new_cookie = await svc.mint_account_session(principal.id,method="existing_session")
                if account_cookie:
                    destination = await svc.authorize(values,account_cookie)
                    response = RedirectResponse(destination,status_code=303,headers=_NO_STORE)
                    if new_cookie:
                        cookie(response,SHOP_ACCOUNT_COOKIE,new_cookie,SHOP_ACCOUNT_TTL)
                elif values.get("prompt") == "none":
                    raise PwaAuthError("login_required")
                elif values.get("method_hint") == "google":
                    destination,browser = await svc.start_google(values)
                    response = RedirectResponse(destination,status_code=303,headers=_NO_STORE)
                    cookie(response,SHOP_LOGIN_COOKIE,browser,300)
                elif values.get("method_hint") == "telegram":
                    destination,browser = await svc.start_telegram(values)
                    response = RedirectResponse(destination,status_code=303,headers=_NO_STORE)
                    cookie(response,SHOP_LOGIN_COOKIE,browser,300)
                else:
                    raise PwaAuthError("login_required")
                await db.commit()
                return response
        except (PwaAuthError,PrincipalError) as exc:
            return error(exc)

    @router.get("/oauth/google/callback")
    async def shop_google_callback(request: Request):
        try:
            values = query(request)
            if set(values) - {"state","code","scope","authuser","prompt"} or not values.get("state") or not values.get("code"):
                raise PwaAuthError("invalid_grant",status_code=400)
            async with session_factory() as db:
                svc = ShopCustomerIssuer(db,settings_obj)
                destination,account = await svc.finish_google(values["state"],values["code"],request.cookies.get(SHOP_LOGIN_COOKIE))
                await db.commit()
                response = RedirectResponse(destination,status_code=303,headers=_NO_STORE)
                cookie(response,SHOP_ACCOUNT_COOKIE,account,SHOP_ACCOUNT_TTL)
                response.delete_cookie(SHOP_LOGIN_COOKIE,path="/",secure=True)
                return response
        except (PwaAuthError,PrincipalError,OidcVerificationError) as exc:
            return error(exc)

    @router.get("/oauth/telegram/return")
    async def shop_telegram_return_page():
        # One-use proof travels only in the fragment, then in a same-origin
        # POST with the HttpOnly initiator cookie. No URL/query proof login.
        html = """<!doctype html><meta name="referrer" content="no-referrer"><script>
const data=Object.fromEntries(new URLSearchParams(location.hash.slice(1)));
history.replaceState(null,'',location.pathname);
fetch('/oauth/telegram/return',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(data)})
.then(r=>r.json()).then(v=>{if(v.destination)location.replace(v.destination);});
</script>"""
        from fastapi.responses import HTMLResponse
        script = html.split("<script>",1)[1].split("</script>",1)[0]
        script_hash = base64.b64encode(hashlib.sha256(script.encode()).digest()).decode()
        return HTMLResponse(html,headers={**_NO_STORE,"X-Frame-Options":"DENY",
            "Content-Security-Policy":f"default-src 'none'; script-src 'sha256-{script_hash}'; connect-src 'self'; base-uri 'none'; frame-ancestors 'none'"})

    @router.post("/oauth/telegram/return")
    async def shop_telegram_return(request: Request):
        try:
            if request.headers.get("origin") != str(settings_obj.SHOP_CUSTOMER_ISSUER).rstrip("/"):
                raise PwaAuthError("browser_binding_mismatch",status_code=403)
            raw = await request.body()
            if len(raw)>1024:
                raise PwaAuthError("invalid_request",status_code=400)
            values = json.loads(raw)
            if not isinstance(values,dict) or set(values)!={"attempt","proof"} or any(not isinstance(v,str) or len(v)>128 for v in values.values()):
                raise PwaAuthError("invalid_request",status_code=400)
            async with session_factory() as db:
                destination,account = await ShopCustomerIssuer(db,settings_obj).finish_telegram(
                    values["attempt"],values["proof"],request.cookies.get(SHOP_LOGIN_COOKIE),
                    active_cookie=request.cookies.get(SHOP_ACCOUNT_COOKIE))
                await db.commit()
                response = JSONResponse({"destination":destination},headers=_NO_STORE)
                cookie(response,SHOP_ACCOUNT_COOKIE,account,SHOP_ACCOUNT_TTL)
                response.delete_cookie(SHOP_LOGIN_COOKIE,path="/",secure=True)
                return response
        except (PwaAuthError,PrincipalError) as exc:
            return error(exc)
        except (ValueError,TypeError):
            return error(PwaAuthError("invalid_request",status_code=400))

    @router.post("/oauth/token")
    async def shop_token(request: Request):
        try:
            if request.headers.get("content-type","").split(";")[0] != "application/x-www-form-urlencoded":
                raise PwaAuthError("invalid_request",status_code=400)
            raw = await request.body()
            if len(raw)>4096:
                raise PwaAuthError("invalid_request",status_code=413)
            from urllib.parse import parse_qs
            params = parse_qs(raw.decode("ascii"),keep_blank_values=True)
            if any(len(v)!=1 for v in params.values()):
                raise PwaAuthError("invalid_request",status_code=400)
            values = {k:v[0] for k,v in params.items()}
            if set(values)-{"grant_type","code","client_id","redirect_uri","code_verifier","state","audience","purpose"}:
                raise PwaAuthError("invalid_request",status_code=400)
            header = request.headers.get("authorization","")
            if not header.startswith("Basic ") or len(header)>2048:
                raise PwaAuthError("invalid_client")
            try:
                client,credential = base64.b64decode(header[6:],validate=True).decode("ascii").split(":",1)
            except (ValueError,UnicodeError):
                raise PwaAuthError("invalid_client") from None
            if client != values.get("client_id"):
                raise PwaAuthError("invalid_client")
            async with session_factory() as db:
                payload = await ShopCustomerIssuer(db,settings_obj).exchange(values,credential)
                await db.commit()
                return JSONResponse(payload,headers=_NO_STORE)
        except (PwaAuthError,PrincipalError) as exc:
            return error(exc)
        except UnicodeError:
            return error(PwaAuthError("invalid_request",status_code=400))

    @router.post("/oauth/parent-switch")
    async def shop_parent_switch(request: Request):
        try:
            raw = await request.body()
            if len(raw) > 2048:
                raise PwaAuthError("invalid_request", status_code=413)
            values = json.loads(raw)
            if (not isinstance(values, dict)
                    or set(values) - {"host", "destination", "native_continuity_verified", "custom_uri"}
                    or not isinstance(values.get("host"), str)):
                raise PwaAuthError("invalid_request", status_code=400)
            auth_header = request.headers.get("authorization", "")
            bearer = auth_header[7:].strip() if auth_header.startswith("Bearer ") else None
            async with session_factory() as db:
                result = await ShopCustomerIssuer(db, settings_obj).plan_parent_switch(
                    host=values["host"],
                    destination=values.get("destination"),
                    native_continuity_verified=values.get("native_continuity_verified") is True,
                    account_cookie=request.cookies.get(SHOP_ACCOUNT_COOKIE),
                    pwa_cookie=request.cookies.get(PWA_SESSION_COOKIE),
                    access_token=bearer,
                    custom_uri=values.get("custom_uri"),
                )
                await db.commit()
                return JSONResponse(result, headers=_NO_STORE)
        except (PwaAuthError, PrincipalError) as exc:
            return error(exc)
        except (ValueError, TypeError):
            return error(PwaAuthError("invalid_request", status_code=400))

    @router.post("/oauth/parent-switch/return")
    async def shop_parent_switch_return(request: Request):
        try:
            raw = await request.body()
            if len(raw) > 2048:
                raise PwaAuthError("invalid_request", status_code=413)
            values = json.loads(raw)
            if (not isinstance(values, dict)
                    or set(values) - {"switch_id", "check_token", "host", "custom_uri"}
                    or not isinstance(values.get("switch_id"), str)
                    or not isinstance(values.get("check_token"), str)
                    or not isinstance(values.get("host"), str)):
                raise PwaAuthError("invalid_request", status_code=400)
            auth_header = request.headers.get("authorization", "")
            bearer = auth_header[7:].strip() if auth_header.startswith("Bearer ") else None
            async with session_factory() as db:
                result = await ShopCustomerIssuer(db, settings_obj).recheck_parent_switch_owner(
                    switch_id=values["switch_id"],
                    check_token=values["check_token"],
                    host=values["host"],
                    account_cookie=request.cookies.get(SHOP_ACCOUNT_COOKIE),
                    pwa_cookie=request.cookies.get(PWA_SESSION_COOKIE),
                    access_token=bearer,
                    custom_uri=values.get("custom_uri"),
                )
                await db.commit()
                return JSONResponse(result, headers=_NO_STORE)
        except (PwaAuthError, PrincipalError) as exc:
            return error(exc)
        except (ValueError, TypeError):
            return error(PwaAuthError("invalid_request", status_code=400))

    return router
