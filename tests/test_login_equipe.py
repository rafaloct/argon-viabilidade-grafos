from pathlib import Path
HTML = (Path(__file__).resolve().parents[1] / "src" / "static_index.html").read_text(encoding="utf-8")

def test_login_equipe_form_submit_e_autocomplete():
    assert 'onsubmit="event.preventDefault();doLogin()"' in HTML
    assert 'autocomplete="username"' in HTML
    assert 'autocomplete="current-password"' in HTML
    assert 'id="loginBtn" type="submit"' in HTML

def test_login_equipe_erro_inline_sem_alert():
    assert 'id="loginErro" role="alert"' in HTML
    bloco = HTML.split("async function doLogin()")[1].split("function doLogout()")[0]
    assert "_loginErro('Login recusado" in bloco
    assert "alert(" not in bloco
    assert "toLowerCase()" in bloco
    assert "btn.disabled = true" in bloco
