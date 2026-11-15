"""Rendering dei template con il contesto comune a tutte le pagine."""

from __future__ import annotations

from fastapi import Request
from fastapi.templating import Jinja2Templates

from app.config import BASE_DIR, impostazioni

template = Jinja2Templates(directory=BASE_DIR / "app" / "template")
template.env.globals["nome_app"] = impostazioni.nome_app
template.env.globals["nome_azienda"] = impostazioni.nome_azienda
template.env.globals["versione_static"] = impostazioni.versione_static


def pagina(
    richiesta: Request,
    nome: str,
    contesto: dict | None = None,
    *,
    stato: int = 200,
    intestazioni: dict | None = None,
):
    """Rende un template inserendo il contesto comune a tutte le pagine."""
    contesto = dict(contesto or {})
    contesto.setdefault("protocollo_https", impostazioni.usa_https)
    return template.TemplateResponse(
        richiesta,
        nome,
        contesto,
        status_code=stato,
        headers=intestazioni,
    )