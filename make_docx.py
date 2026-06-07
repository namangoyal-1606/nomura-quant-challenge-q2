"""Create documentation.docx without external dependencies."""

import zipfile
from pathlib import Path

CONTENT = """Question 2: Interest Rate Curve Construction

1. Overview
This solution bootstraps cash and swap discount curves, prices a 25Y interest rate swap, and computes analytical risk sensitivities. The implementation is in C++17 (solution.cpp with headers) and was validated against a Python reference (validate.py).

2. Assumptions
- Valuation date t0 = 0; notional N = 100 (fixed by problem statement).
- Day count: DCF(t2,t1) = (t2 - t1) / 360.0 (always double division).
- Tenor: nD=n days, nW=n*7 days, nM=n*30 days, nY=n*360 days.
- Calibration swaps use semi-annual legs; maturities < 6M use single payment.
- Pricing swap uses input frequencies (1m fixed, 6m float).
- Two independent single discount curves from cash rates and par swap rates.
- Interpolation on ln(DF): Linear and Averaged Quadratic (AQ).
- First and last AQ segments fall back to linear interpolation.
- PV calculated from fixed-rate payer perspective.
- Swap bootstrap uses closed-form DF(T) isolation (no numerical root-finding).
- Swap bootstrap uses telescoping identity (floating leg PV = 1 - DF(T)) for aligned semi-annual calibration swaps.
- Off-pillar dates during bootstrap use linear-on-ln(DF) interpolation; AQ applies only after bootstrap for pricing and risk.
- Analytical risk only (no bump-and-revalue in submitted solution).

3. Mathematics

3.1 Cash curve
DF(T) = 1 / (1 + r_cash * DCF(T,0))

3.2 Swap curve bootstrap (telescoping)
For aligned semi-annual calibration swaps, floating leg PV telescopes to 1 - DF(T).
For pillar T >= 6M:
DF(T) = (1 - r_par * A_known) / (r_par * DCF_n + 1)
where A_known is the fixed-leg annuity over prior periods. This avoids explicit forward-rate loops and stabilises the bootstrap Jacobian.

3.3 Interpolation
Linear on ln(DF):
ln DF(t) = ln DF_i + alpha * (ln DF_{i+1} - ln DF_i)

Averaged Quadratic:
ln DF(t) = w * Q_i(t) + (1-w) * Q_{i+1}(t)

3.4 Swap pricing
Explicit forward rates: F(t1,t2) = (DF(t1)/DF(t2) - 1) / DCF(t1,t2)
PV = sum(float CF * DF) - sum(fixed CF * DF)

3.5 Analytical risk
Chain rule: dPV/dq_k = sum_t (dPV/dDF(t)) * (dDF(t)/dDF_j) * (dDF_j/dq_k)
- Layer 1: dPV/dDF from fixed and floating leg cash flows
- Layer 2: interpolation Jacobian (linear or AQ on ln DF)
- Layer 3: bootstrap Jacobian (cash: diagonal; swap: closed-form + cross-pillar terms)

4. Architecture
- tenor.h: day-count and tenor parsing
- io.h: CSV input/output
- curve.h: bootstrap and interpolation
- swap.h: payment schedules and pricing
- risk.h: analytical sensitivities
- solution.cpp: main driver

5. Validation
The C++ submission computes risk analytically only (no bump-and-revalue).
Python validate.py is a sandbox cross-check using central-difference bumps:
  f'(x) ~ (f(x+h) - f(x-h)) / (2h), error O(h^2).
Cash risks match central-difference to ~1e-3 (1D pillar has negligible true exposure).
Bootstrap Jacobian uses corrected interpolation derivatives: d(ln DF)/dDF_i = (1-alpha)/DF_i (alpha was previously swapped in bootstrap interp only). After telescoping + alpha fix, all swap risks match central-difference to ~1e-3 (1D pillar negligible exposure only).
C++ output matches Python analytical results exactly.

6. Q3 Design Notes (not implemented)
Future extension: Curve class with pluggable InterpStrategy and Instrument interface for generic cashflow pricing.
"""

W_NS = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'


def esc(text):
    return text.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')


def para(text, bold=False):
    if bold:
        return f'<w:p><w:r><w:rPr><w:b/></w:rPr><w:t>{esc(text)}</w:t></w:r></w:p>'
    return f'<w:p><w:r><w:t>{esc(text)}</w:t></w:r></w:p>'


def build_document_xml():
    parts = ['<?xml version="1.0" encoding="UTF-8" standalone="yes"?>']
    parts.append(f'<w:document {W_NS}><w:body>')
    for line in CONTENT.split('\n'):
        bold = line.startswith(tuple('123456789')) or line.endswith(':') and len(line) < 40
        parts.append(para(line, bold=bold and not line.startswith(' ')))
    parts.append('</w:body></w:document>')
    return ''.join(parts)


def main():
    out = Path(__file__).parent / 'documentation.docx'
    content_types = '''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
  <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
  <Default Extension="xml" ContentType="application/xml"/>
  <Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>
</Types>'''
    rels = '''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>
</Relationships>'''

    with zipfile.ZipFile(out, 'w', zipfile.ZIP_DEFLATED) as zf:
        zf.writestr('[Content_Types].xml', content_types)
        zf.writestr('_rels/.rels', rels)
        zf.writestr('word/document.xml', build_document_xml())
    print(f'Wrote {out}')


if __name__ == '__main__':
    main()
