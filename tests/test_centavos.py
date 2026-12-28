"""Testes do modelo "Desafio dos 10 centavos". Rodar: python3 tests/test_centavos.py [pasta-de-capturas]"""
import json, pathlib, sys
from playwright.sync_api import sync_playwright

URL = (pathlib.Path(__file__).resolve().parent.parent / "index.html").as_uri()
KEY = "cofre2027.v1"
SHOTS = sys.argv[1] if len(sys.argv) > 1 else None
norm = lambda s: s.replace("\u00a0", " ")

def open_page(browser, saved=None, width=1200, scheme="light"):
    ctx = browser.new_context(viewport={"width": width, "height": 850}, color_scheme=scheme)
    page = ctx.new_page()
    page.errors = []
    page.on("pageerror", lambda e: page.errors.append(str(e)))
    if saved:
        page.add_init_script(f"if(!localStorage.getItem('{KEY}'))localStorage.setItem('{KEY}',{json.dumps(json.dumps(saved))})")
    page.set_default_timeout(4000)
    page.goto(URL, wait_until="domcontentloaded")
    return page

def state(p): return p.evaluate("cofrinhoApp.getState()")
def text(p, s): return norm(p.inner_text(s))
def choose(p, step="40"):
    p.select_option("#cMode", "centavos")
    p.select_option("#cStep", step)
    p.click("#cfgForm button[type=submit]")

def test_cartela_soma_exata_e_ultimo_valor(b):
    for step, goal, last in (("5", 3159.45, "17,75"), ("10", 6283.5, "35,40"), ("20", 12531.6, "70,70"), ("40", 25027.8, "141,30")):
        p = open_page(b); choose(p, step)
        assert state(p)["goal"] == goal
        full = {**state(p), "done": list(range(354))}
        assert p.evaluate("s=>cofrinhoApp.summary(s).saved", full) == goal
        p.click("#pages button:last-child")
        assert text(p, ".sq:last-child .a") == last
        assert not p.errors, p.errors

def test_centavos_aparecem_com_duas_casas(b):
    p = open_page(b); choose(p)
    assert text(p, ".sq .a") == "0,10"
    p.click(".sq")
    assert text(p, "#tSaved") == "R$ 0,10"

def test_paginas_de_60(b):
    p = open_page(b); choose(p)
    assert p.locator(".sq").count() == 60 and p.locator("#pages button").count() == 6
    p.click("#pages button:last-child")
    assert p.locator(".sq").count() == 54

def test_sugestao_marca_e_desfaz(b):
    p = open_page(b); choose(p)
    p.fill("#sgVal", "50"); p.click("#sgForm button[type=submit]")
    assert "R$ 49,70" in text(p, "#sgTxt")
    p.click("#sgMark"); assert text(p, "#tSaved") == "R$ 49,80"
    p.click("#toastBtn"); assert text(p, "#tSaved") == "R$ 0"

def test_progresso_volta_ao_recarregar(b):
    p = open_page(b); choose(p); p.click(".sq")
    p.reload(wait_until="domcontentloaded")
    s = state(p); assert (s["mode"], s["goal"], s["done"]) == ("centavos", 25027.8, [0])
    assert p.input_value("#cMode") == "centavos" and p.input_value("#cStep") == "40"

def test_trocar_de_modelo_pede_confirmacao(b):
    p = open_page(b, {"goal": 40000, "mode": "cartela", "seed": 2027, "done": [1, 2], "dates": {}, "extras": []})
    choose(p)
    assert p.is_visible("#warn") and state(p)["done"] == [1, 2]
    p.click("#warnNo"); assert state(p)["mode"] == "cartela" and p.is_visible("#cGoal")

def test_modelos_antigos_continuam_iguais(b):
    for mode, n in (("cartela", 100), ("progressivo", 52), ("fixo", 52)):
        p = open_page(b, {"goal": 40000, "mode": mode, "seed": 2027, "done": [0, 3], "dates": {}, "extras": []})
        assert p.locator(".sq").count() == n and not p.is_visible("#pages") and not p.is_visible("#sgForm")
        assert state(p)["done"] == [0, 3]
        assert p.evaluate("s=>cofrinhoApp.summary(s).saved", {**state(p), "done": list(range(n))}) == 40000

def test_sem_rolagem_lateral(b):
    for w, scheme in ((390, "dark"), (768, "light"), (1200, "light")):
        p = open_page(b, width=w, scheme=scheme); choose(p); p.fill("#sgVal", "50"); p.click("#sgForm button[type=submit]")
        assert p.evaluate("document.documentElement.scrollWidth") <= w
        assert p.evaluate("[...document.querySelectorAll('.sq')].filter(e=>e.scrollWidth>e.clientWidth+1).length") == 0
        assert p.evaluate("[...document.querySelectorAll('#ms b')].filter(e=>e.scrollWidth>e.clientWidth+1).length") == 0
        p.wait_for_timeout(4200)
        if SHOTS: p.screenshot(path=f"{SHOTS}/cofre-{w}.png", full_page=True)

if __name__ == "__main__":
    bad = 0
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        for name, fn in [(k, v) for k, v in globals().items() if k.startswith("test_")]:
            try: fn(b); print("ok   ", name)
            except Exception as e: bad += 1; print("FALHA", name, repr(e)[:160].replace("\n", " "))
    sys.exit(bad > 0)
