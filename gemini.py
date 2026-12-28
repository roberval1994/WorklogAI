"""Cliente mínimo para a API REST do Google Gemini.

A key é lida da variável de ambiente GEMINI_API_KEY (nunca fica no código).
O modelo é configurável por GEMINI_MODEL (padrão: gemini-2.5-flash).

Endpoint usado:
    POST https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent
    Header: x-goog-api-key: <sua key>
"""

from __future__ import annotations

import json
import socket
import time
import urllib.error
import urllib.request

import settings

API_BASE = "https://generativelanguage.googleapis.com/v1beta/models"
DEFAULT_MODEL = settings.DEFAULT_MODEL


class GeminiError(Exception):
    """Erro ao falar com a API do Gemini (com mensagem amigável).

    O atributo `detail` carrega o erro bruto (corpo da resposta, código HTTP,
    etc.) para registro no log, sem a truncagem aplicada à mensagem amigável.
    """

    def __init__(self, message: str, detail: str = "", status: int | None = None):
        super().__init__(message)
        self.detail = detail or message
        self.status = status  # código HTTP, quando aplicável


def current_model() -> str:
    """Retorna o modelo configurado (para exibição/log)."""
    return settings.get_model()


def _get_api_key() -> str:
    key = settings.get_api_key()
    if not key:
        raise GeminiError(
            "A chave do Gemini ainda não foi configurada. "
            "Abra a seção 'Configuração' no app e cole a sua chave."
        )
    return key


# Códigos HTTP transitórios que justificam nova tentativa automática.
_RETRIABLE_STATUS = {429, 500, 503}


def generate(prompt: str, *, timeout: int = 60, retries: int = 3) -> str:
    """Envia um prompt ao Gemini e retorna o texto gerado.

    Em erros transitórios (429/500/503 — sobrecarga/limite temporário), tenta
    novamente algumas vezes com espera crescente antes de desistir.
    """
    api_key = _get_api_key()
    model = settings.get_model()
    url = f"{API_BASE}/{model}:generateContent"

    last_error: GeminiError | None = None
    for attempt in range(1, retries + 1):
        try:
            return _single_request(url, model, prompt, api_key, timeout)
        except GeminiError as exc:
            last_error = exc
            if getattr(exc, "status", None) in _RETRIABLE_STATUS and attempt < retries:
                # Espera crescente: 2s, 4s, 6s...
                time.sleep(2 * attempt)
                continue
            raise
    # Em teoria inalcançável, mas mantém o tipo de retorno coerente.
    assert last_error is not None
    raise last_error


def _single_request(
    url: str, model: str, prompt: str, api_key: str, timeout: int
) -> str:
    """Faz uma única chamada à API e retorna o texto, ou levanta GeminiError."""
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
    }
    data = json.dumps(payload).encode("utf-8")

    request = urllib.request.Request(
        url,
        data=data,
        headers={
            "Content-Type": "application/json",
            "x-goog-api-key": api_key,
        },
        method="POST",
    )

    try:
        with urllib.request.urlopen(request, timeout=timeout) as resp:
            body = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        raise GeminiError(
            f"A API do Gemini retornou erro {exc.code}. "
            f"Verifique sua key e o modelo. Detalhe: {detail[:500]}",
            detail=f"HTTP {exc.code} em {url}\n\n{detail}",
            status=exc.code,
        ) from exc
    except (socket.timeout, TimeoutError) as exc:
        raise GeminiError(
            f"A conexão com a API do Gemini excedeu o tempo limite ({timeout}s). "
            "A requisição chegou a sair, mas a resposta não voltou a tempo. "
            "Isso costuma ser bloqueio de rede/proxy ou interceptação de TLS. "
            "Verifique sua conexão, firewall ou proxy corporativo.",
            detail=(
                f"TimeoutError (timeout={timeout}s) ao acessar {url}. "
                f"Modelo: {model}. Causa provável: proxy/firewall/TLS interception. "
                f"Erro bruto: {exc!r}"
            ),
        ) from exc
    except urllib.error.URLError as exc:
        # URLError pode encapsular um timeout ou erro de SSL.
        reason = exc.reason
        if isinstance(reason, (socket.timeout, TimeoutError)):
            raise GeminiError(
                f"A conexão com a API do Gemini excedeu o tempo limite ({timeout}s).",
                detail=f"URLError/timeout ao acessar {url}: {reason!r}",
            ) from exc
        raise GeminiError(
            f"Não foi possível conectar à API do Gemini: {reason}",
            detail=f"URLError ao acessar {url}: {reason!r}",
        ) from exc

    return _extract_text(body)


def _extract_text(body: dict) -> str:
    """Extrai o texto da resposta do Gemini, tratando formatos variados."""
    try:
        candidates = body.get("candidates", [])
        if not candidates:
            # Pode ter sido bloqueado por filtro de segurança.
            feedback = body.get("promptFeedback", {})
            if feedback:
                raise GeminiError(
                    f"O Gemini não retornou conteúdo. Feedback: {feedback}"
                )
            raise GeminiError("O Gemini não retornou nenhum candidato de resposta.")
        parts = candidates[0].get("content", {}).get("parts", [])
        text = "".join(part.get("text", "") for part in parts).strip()
        if not text:
            raise GeminiError("A resposta do Gemini veio vazia.")
        return text
    except (KeyError, IndexError, TypeError) as exc:
        raise GeminiError(f"Formato inesperado na resposta do Gemini: {exc}") from exc
