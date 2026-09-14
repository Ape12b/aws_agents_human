import pytest
from app.agent.stock_research import _supplier_evidence, StockResearchAgent


class Response:
    def __init__(self, text): self.text, self.content = text, text.encode()
    def raise_for_status(self): pass


def test_supplier_evidence_requires_matching_thickness_and_fit(monkeypatch):
    monkeypatch.setattr("app.agent.stock_research.httpx.get", lambda *a, **k: Response('<html><script>0.125 x 999 x 999</script><p>Aluminum 0.125&quot; x 72&quot; x 144&quot; 3003 H14</p></html>'))
    assert _supplier_evidence("https://example.com", "aluminum", .125, 70, 130, True)
    assert _supplier_evidence("https://example.com", "aluminum", .25, 70, 130, True) is None
    assert _supplier_evidence("https://example.com", "aluminum", .125, 80, 150, True) is None
    assert _supplier_evidence("https://example.com", "aluminum", .125, 130, 70, False) is None
    assert _supplier_evidence("https://example.com", "aluminum", .125, 130, 70, True)


def test_irrelevant_search_results_are_not_supplier_leads(monkeypatch):
    monkeypatch.setenv("APP_ENV", "local")
    monkeypatch.setattr("app.agent.stock_research.SUPPLIER_PAGES", {})
    monkeypatch.setattr("app.agent.stock_research.httpx.get", lambda *a, **k: Response('<rss><channel><item><title>Aluminum encyclopedia</title><link>https://example.com/wiki</link><description>A chemical element</description></item></channel></rss>'))
    assert StockResearchAgent().search(material="aluminum", thickness=.125, width=70, height=130) == []
