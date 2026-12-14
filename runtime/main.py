"""トムソンのログイン画面。

認証情報はソースに書かない。起動前に環境変数を置く。

- THOMSON_USER
- THOMSON_PASSWORD
- THOMSON_SESSION_SECRET
"""

import os
import secrets
from html import escape

from fastapi import FastAPI, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from starlette.middleware.sessions import SessionMiddleware

app = FastAPI()
app.add_middleware(
    SessionMiddleware,
    secret_key=os.environ.get("THOMSON_SESSION_SECRET") or secrets.token_hex(32),
    session_cookie="thomson_session",
    same_site="lax",
    https_only=False,
)

LOGIN = "/thomson/login"


def logged_in(request: Request) -> bool:
    user = os.environ.get("THOMSON_USER", "")
    return bool(user) and request.session.get("user") == user


def page(error: str = "") -> str:
    message = f'<p class="msg">{error}</p>' if error else ""
    return f"""<!doctype html>
<html lang="ja">
<meta charset="utf-8">
<title>ログイン</title>
<style>
body {{font:16px sans-serif;margin:48px;color:#203347}}
form {{display:grid;gap:12px;max-width:320px}}
label {{display:grid;gap:4px}}
input, button {{font:inherit;padding:8px}}
button {{background:#245b83;color:white;border:0;border-radius:4px}}
.msg {{color:#8a3100}}
</style>
<h1>ログイン</h1>
{message}
<form method="post" action="{LOGIN}">
<label>ID<input name="user_id" autocomplete="username" required></label>
<label>パスワード<input name="password" type="password" autocomplete="current-password" required></label>
<button>ログイン</button>
</form>
"""


@app.get(LOGIN, response_class=HTMLResponse)
def login_form():
    return page()


@app.post(LOGIN, response_class=HTMLResponse)
def login_submit(request: Request, user_id: str = Form(), password: str = Form()):
    expected_user = os.environ.get("THOMSON_USER", "")
    expected_password = os.environ.get("THOMSON_PASSWORD", "")
    if (
        expected_user
        and expected_password
        and secrets.compare_digest(user_id, expected_user)
        and secrets.compare_digest(password, expected_password)
    ):
        request.session["user"] = expected_user
        return RedirectResponse("/thomson/", status_code=303)
    request.session.clear()
    return HTMLResponse(page("IDまたはパスワードが違います"), status_code=401)


@app.get("/thomson", include_in_schema=False)
@app.get("/thomson/")
def home(request: Request):
    if not logged_in(request):
        return RedirectResponse(LOGIN, status_code=303)
    user = escape(request.session.get("user", ""))
    return HTMLResponse(
        f'<!doctype html><html lang="ja"><meta charset="utf-8"><title>トムソン</title><p>ログイン済みです（{user}）</p>'
    )
