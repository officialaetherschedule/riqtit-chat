"""Serves the rendered legal documents at /legal/terms and /legal/privacy."""
from pathlib import Path

import markdown
from fastapi import APIRouter, HTTPException
from fastapi.responses import HTMLResponse

router = APIRouter()

DOCS = Path(__file__).resolve().parent.parent.parent / "docs" / "legal"


def _render(name: str) -> HTMLResponse:
    path = DOCS / name
    if not path.exists():
        raise HTTPException(status_code=404, detail={"error": "ERR_NOT_FOUND"})
    md = markdown.markdown(path.read_text(), extensions=["tables", "fenced_code"])
    html = f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Riqtit Savings — Legal</title>
<style>
:root {{ --violet: #400D9D; }}
body {{ font-family: Inter, system-ui, sans-serif; margin: 0; color: #1F2329; line-height: 1.6; }}
header {{ background: var(--violet); color: #fff; padding: 24px 32px; }}
header h1 {{ margin: 0; font-size: 20px; }}
main {{ max-width: 860px; margin: 0 auto; padding: 32px 24px 64px; }}
table {{ border-collapse: collapse; width: 100%; margin: 16px 0; }}
th, td {{ border: 1px solid #E4E7EA; padding: 8px 12px; text-align: left; }}
th {{ background: #F2EDFA; }}
h2 {{ border-bottom: 2px solid #F2EDFA; padding-bottom: 6px; }}
</style></head>
<body><header><h1>Riqtit Savings</h1></header>
<main>{md}</main></body></html>"""
    return HTMLResponse(html)


@router.get("/legal/terms", response_class=HTMLResponse)
def legal_terms():
    return _render("TERMS_AND_CONDITIONS.md")


@router.get("/legal/privacy", response_class=HTMLResponse)
def legal_privacy():
    return _render("PRIVACY_POLICY.md")
