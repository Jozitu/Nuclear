"""Tests for optional GeminiExtractor with httpx.MockTransport."""

import json
from decimal import Decimal

import httpx

from app.extraction import GeminiExtractor, HeuristicExtractor


def test_gemini_extractor_success() -> None:
    def handler(_: httpx.Request) -> httpx.Response:
        body = {
            "candidates": [
                {
                    "content": {
                        "parts": [
                            {
                                "text": json.dumps(
                                    {
                                        "moeda_detectada": "USD",
                                        "incoterm_detectado": "FOB",
                                        "avisos": [],
                                        "linhas": [
                                            {
                                                "descricao": "Cabo ADSS 6FO",
                                                "part_number": "ADSS-6FO",
                                                "quantidade": "2000",
                                                "unidade": "m",
                                                "preco_unitario": "0.42",
                                                "moeda": "USD",
                                                "incoterm": "FOB",
                                                "ncm": "85447010",
                                                "valor_total": "840.00",
                                                "origem_referencia": "texto:l1",
                                                "origem_trecho": "ADSS-6FO 2000m USD 0.42/m FOB",
                                            }
                                        ],
                                    }
                                )
                            }
                        ]
                    }
                }
            ]
        }
        return httpx.Response(200, json=body)

    client = httpx.Client(transport=httpx.MockTransport(handler))
    extractor = GeminiExtractor(
        api_key="fake-key",
        fallback=HeuristicExtractor(),
        client=client,
    )
    res = extractor.extract(origem_tipo="texto", text="ADSS-6FO 2000m USD 0.42/m FOB")
    assert res.erro is None
    assert len(res.linhas) == 1
    assert res.linhas[0].preco_unitario == Decimal("0.42")
    assert res.linhas[0].origem_referencia == "texto:l1"


def test_gemini_extractor_fallback_on_failure() -> None:
    def handler(_: httpx.Request) -> httpx.Response:
        return httpx.Response(503, json={"error": "unavailable"})

    client = httpx.Client(transport=httpx.MockTransport(handler))
    extractor = GeminiExtractor(
        api_key="fake-key",
        fallback=HeuristicExtractor(),
        client=client,
    )
    res = extractor.extract(origem_tipo="texto", text="ADSS-6FO 2000m USD 0.42/m FOB")
    assert res.erro is None
    assert len(res.linhas) == 1
    assert any("LLM indisponível" in a for a in res.avisos)
