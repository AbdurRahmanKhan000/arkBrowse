"""Built-in diagnostics page (arkbrowse://diagnostics).

Shows why video/captcha/speed behave as they do, with a copyable
report containing NO personal data (no URLs visited, no cookies,
no username, no IP). Codec/EME rows are filled by JavaScript in the
page itself (canPlayType / requestMediaKeySystemAccess), so they
reflect the real engine on the user's machine.
"""

from __future__ import annotations

import html
import os
import platform
import sys

from .config import APP_NAME, APP_VERSION, BRAND_RED


def collect_diagnostics(settings_manager, incognito: bool = False, extra: dict | None = None) -> dict:
    """Engine/settings facts only — safe to copy and share."""
    info: dict[str, str] = {
        "app": f"{APP_NAME} {APP_VERSION}",
        "platform": f"{platform.system()} {platform.release()} ({sys.platform})",
        "python": platform.python_version(),
        "window": "incognito" if incognito else "normal",
        "remember_me": str(bool(settings_manager.get("remember_me_enabled"))),
        "cookie_cache_mode": (
            "memory-only (incognito)"
            if incognito
            else (
                "persistent (Remember me on)"
                if settings_manager.get("remember_me_enabled")
                else "memory-only"
            )
        ),
        "hardware_video_acceleration": str(
            bool(settings_manager.get("hardware_video_acceleration"))
        ),
        "chromium_flags": os.environ.get("QTWEBENGINE_CHROMIUM_FLAGS", "(default)"),
        "blocking_enabled": str(bool(settings_manager.get("adblock_enabled"))),
        "blocking_mode": str(settings_manager.get("blocking_mode") or "standard"),
        "accept_language": str(settings_manager.get("accept_language") or ""),
        "diagnostic_logging": str(bool(settings_manager.get("diagnostic_logging_enabled"))),
    }
    if extra:
        for key, value in extra.items():
            info[str(key)] = str(value)
    try:
        from PyQt6.QtWebEngineCore import (
            qWebEngineChromiumVersion,
            qWebEngineVersion,
        )

        info["qtwebengine"] = qWebEngineVersion()
        info["chromium"] = qWebEngineChromiumVersion()
    except Exception as exc:  # pragma: no cover - engine always present in app
        info["qtwebengine"] = f"unknown ({exc})"
        info["chromium"] = "unknown"
    try:
        from PyQt6.QtCore import QT_VERSION_STR

        info["qt"] = QT_VERSION_STR
    except Exception:
        info["qt"] = "unknown"
    return info


def diagnostics_report_text(info: dict) -> str:
    lines = [f"{APP_NAME} diagnostics (no personal data)"]
    lines += [f"{key}: {value}" for key, value in info.items()]
    lines.append("codecs/eme: see page rows (filled by the engine)")
    return "\n".join(lines)


def build_diagnostics_html(info: dict, palette: dict) -> str:
    rows = "".join(
        f"<tr><td>{html.escape(str(k))}</td><td>{html.escape(str(v))}</td></tr>"
        for k, v in info.items()
    )
    report = html.escape(diagnostics_report_text(info))
    bg = palette.get("bg", "#101114")
    panel = palette.get("panel", "#17181D")
    text = palette.get("text", "#F5F5F7")
    dim = palette.get("text_dim", "#A1A1A6")
    border = palette.get("border", "#30313A")
    accent = palette.get("accent", BRAND_RED)
    return f"""<!DOCTYPE html><html><head><meta charset="utf-8">
<title>arkBrowse Diagnostics</title><style>
body{{background:{bg};color:{text};font-family:"Segoe UI",system-ui,sans-serif;
margin:0;padding:40px 20px;line-height:1.55}}
main{{max-width:760px;margin:0 auto}}
h1{{font-size:26px;margin:0 0 6px}} h1 span{{color:{accent}}}
p{{color:{dim}}} table{{width:100%;border-collapse:collapse;background:{panel};
border:1px solid {border};border-radius:14px;overflow:hidden}}
td{{padding:9px 14px;border-bottom:1px solid {border};font-size:14px;
word-break:break-word}} td:first-child{{color:{dim};width:240px}}
button{{background:{accent};color:#fff;border:0;border-radius:999px;
padding:9px 18px;font-weight:600;cursor:pointer;margin:16px 0}}
pre{{background:{panel};border:1px solid {border};border-radius:14px;
padding:14px;white-space:pre-wrap;font-size:13px}}
</style></head><body><main>
<h1>ark<span>Browse</span> Diagnostics</h1>
<p>Engine, video codec and privacy-mode facts from this machine.
This report contains no personal data — safe to copy and share when
reporting a video, captcha or speed problem.</p>
<table>{rows}
<tr><td>user_agent</td><td id="ua">checking…</td></tr>
<tr><td>h264</td><td id="c-h264">checking…</td></tr>
<tr><td>vp9</td><td id="c-vp9">checking…</td></tr>
<tr><td>av1</td><td id="c-av1">checking…</td></tr>
<tr><td>aac</td><td id="c-aac">checking…</td></tr>
<tr><td>widevine_eme</td><td id="eme">not checked (button below)</td></tr>
<tr><td>service_worker</td><td id="sw">checking…</td></tr>
<tr><td>timezone</td><td id="tz">checking…</td></tr>
<tr><td>languages</td><td id="langs">checking…</td></tr>
</table>
<button onclick="copyReport()">Copy report</button>
<button onclick="checkEme()">Check Widevine (EME)</button>
<p><strong>Reading the codec rows:</strong> if h264/aac say
"not supported", Facebook/Instagram reels and other H.264 video can
start then stop — Qt's prebuilt WebEngine may not include proprietary
codecs. That is an engine ceiling, not a blocking bug. Options:
sites that offer VP9/AV1 still play, pause blocking on the site, or
open the page in your default browser (Ctrl+K).</p>
<p>Widevine is checked only when you press the button: automatic EME
probing on page open is one suspect in a Windows exit reported
2026-12-30, so diagnostics must open safely first.</p>
<pre id="report">{report}</pre>
<script>
var v=document.createElement('video');
function cp(id,type){{var r=v.canPlayType(type);
document.getElementById(id).textContent=r?('supported ('+r+')'):'not supported';}}
cp('c-h264','video/mp4; codecs="avc1.640028"');
cp('c-vp9','video/webm; codecs="vp9"');
cp('c-av1','video/mp4; codecs="av01.0.05M.08"');
cp('c-aac','audio/mp4; codecs="mp4a.40.2"');
document.getElementById('ua').textContent=navigator.userAgent;
document.getElementById('tz').textContent=
Intl.DateTimeFormat().resolvedOptions().timeZone||'unknown';
document.getElementById('langs').textContent=
(navigator.languages||[]).join(', ');
function setEme(t){{document.getElementById('eme').textContent=t;}}
function checkEme(){{
setEme('checking…');
try{{
if(navigator.requestMediaKeySystemAccess){{
navigator.requestMediaKeySystemAccess('com.widevine.alpha',
[{{initDataTypes:['cenc'],videoCapabilities:[{{contentType:'video/mp4; codecs="avc1.640028"'}}]}}])
.then(function(){{setEme('available');}})
.catch(function(e){{setEme('not available ('+(e&&e.name?e.name:'error')+')');}});
}}else{{setEme('not available (no EME API)');}}
}}catch(e){{setEme('error ('+(e&&e.name?e.name:'unknown')+')');}}
}}
document.getElementById('sw').textContent=
('serviceWorker' in navigator)?(navigator.serviceWorker.controller?'controlled':'supported, not controlling'):'not supported';
function copyReport(){{
var extra='\\nuser_agent: '+navigator.userAgent
+'\\nh264: '+document.getElementById('c-h264').textContent
+'\\nvp9: '+document.getElementById('c-vp9').textContent
+'\\nav1: '+document.getElementById('c-av1').textContent
+'\\naac: '+document.getElementById('c-aac').textContent
+'\\nwidevine_eme: '+document.getElementById('eme').textContent
+'\\nservice_worker: '+document.getElementById('sw').textContent
+'\\ntimezone: '+document.getElementById('tz').textContent;
var t=document.getElementById('report').textContent+extra;
if(navigator.clipboard){{navigator.clipboard.writeText(t);}}
}}
</script></main></body></html>"""
