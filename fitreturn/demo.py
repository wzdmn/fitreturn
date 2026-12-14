"""Clearly-labelled demo illustration used when no Clothsy key is set.

This is a synthetic SVG mannequin wearing a flat garment silhouette. It is
NOT a try-on result and says so on the image itself, so screenshots and
the demo video can never be mistaken for real API output.
"""

import html


def demo_svg(garment, size):
    title = html.escape(garment["title"])
    color = garment.get("color", "#7a9e7e")
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="480" height="600" viewBox="0 0 480 600">
<rect width="480" height="600" fill="#f4f1ea"/>
<text x="240" y="42" text-anchor="middle" font-family="sans-serif" font-size="17" font-weight="bold" fill="#8a4b2a">DEMO MODE — synthetic illustration</text>
<text x="240" y="66" text-anchor="middle" font-family="sans-serif" font-size="13" fill="#666">Not a real try-on. Set CLOTHSY_API_KEY for live Clothsy results.</text>
<circle cx="240" cy="130" r="34" fill="#d9c2a5"/>
<path d="M240 164 L205 210 L200 430 L228 430 L236 320 L244 320 L252 430 L280 430 L275 210 Z" fill="#cbb59b"/>
<path d="M198 205 Q240 185 282 205 L300 300 L272 308 L274 400 Q240 415 206 400 L208 308 L180 300 Z" fill="{color}" stroke="#00000022"/>
<text x="240" y="480" text-anchor="middle" font-family="sans-serif" font-size="19" font-weight="bold" fill="#222">{title}</text>
<text x="240" y="508" text-anchor="middle" font-family="sans-serif" font-size="15" fill="#555">Recommended size {html.escape(str(size))} · fit check only</text>
<rect x="90" y="532" width="300" height="34" rx="17" fill="#8a4b2a"/>
<text x="240" y="554" text-anchor="middle" font-family="sans-serif" font-size="13" fill="#fff">AI try-on appears here in live mode</text>
</svg>"""
