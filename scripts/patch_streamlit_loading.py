"""Install a startup cover in Streamlit 1.65.0 during the Docker build.

The original template is backed up alongside index.html. Run with --restore
before starting Streamlit to restore that template. Recheck this integration
when upgrading Streamlit because the outer HTML is an internal package file.
"""

import argparse
import importlib.util
import re
from importlib.metadata import version
from pathlib import Path

MARKER = "<!-- visionx-startup-cover-v1 -->"
STYLE = """
<!-- visionx-startup-cover-v1 -->
<style id="vx-shell-style">
  html, body { margin: 0; background: #E8ECF2; }
  #root { visibility: hidden; }
  #vx-shell-cover {
    position: fixed; inset: 0; z-index: 2147483647;
    display: grid; place-content: center; gap: 14px;
    background: linear-gradient(180deg, #B3BFD5 0%, #D3DAE7 36%, #E8ECF2 100%);
    color: #14161B; text-align: center; font: 500 16px system-ui, sans-serif;
  }
  #vx-shell-cover [hidden] { display: none; }
  #vx-shell-cover button {
    font: inherit; color: inherit; background: #F7F8FA;
    border: 1px solid #DDE2EA; padding: 8px 16px; border-radius: 8px; cursor: pointer;
  }

  #vx-shell-message::before {
    content: "";
    display: block;
    width: 18px;
    height: 18px;
    margin: 0 auto 14px;
    box-sizing: border-box;
    border: 2px solid rgba(75, 63, 168, 0.2);
    border-top-color: #4B3FA8;
    border-radius: 50%;
    animation: vx-loading-spin 0.85s linear infinite;
  }
  @keyframes vx-loading-spin {
    to { transform: rotate(360deg); }
  }
  @media (prefers-reduced-motion: reduce) {
    #vx-shell-message::before { animation: none; }
  }
</style>
"""
COVER = """
<div id="vx-shell-cover" role="status" aria-live="polite">
  <span id="vx-shell-message">Loading VisionX…</span>
  <button id="vx-shell-show" type="button" hidden>Show application</button>
</div>
<script>
(() => {
  let finished = false;
  const timer = setTimeout(() => {
    if (finished) return;
    document.getElementById("vx-shell-message").textContent =
      "Still loading. You can show the application to check its status.";
    document.getElementById("vx-shell-show").hidden = false;
  }, 12000);

  function showApplication() {
    if (finished) return;
    finished = true;
    clearTimeout(timer);
    window.removeEventListener("message", onViewerReady);
    document.getElementById("vx-shell-cover").remove();
    document.getElementById("vx-shell-style").remove();
  }
  function onViewerReady(event) {
    if (event.origin !== location.origin || event.data?.type !== "visionx:viewer-ready") return;
    const viewer = document.querySelector('iframe[title="before_upload.visionx_before_upload"]');
    if (viewer && event.source === viewer.contentWindow) showApplication();
  }
  window.addEventListener("message", onViewerReady);
  document.getElementById("vx-shell-show").addEventListener("click", showApplication);
})();
</script>
"""


def patch(template):
    if MARKER in template:
        # Refresh an installed cover without replacing its original backup.
        style = STYLE.split(MARKER, 1)[1].strip()
        updated, count = re.subn(
            r'<style id="vx-shell-style">.*?</style>',
            lambda match: style,
            template,
            count=1,
            flags=re.DOTALL,
        )
        if count != 1:
            raise RuntimeError("Existing loading style is missing. Restore before patching.")
        return updated
    if template.count("</head>") != 1 or template.count("<body>") != 1:
        raise RuntimeError("Unexpected Streamlit template. No changes were made.")
    if 'id="root"' not in template:
        raise RuntimeError("Streamlit root element is missing. No changes were made.")
    return template.replace("</head>", STYLE + "</head>", 1).replace("<body>", "<body>" + COVER, 1)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--restore", action="store_true")
    args = parser.parse_args()
    spec = importlib.util.find_spec("streamlit")
    if spec is None or spec.origin is None:
        raise RuntimeError("Install Streamlit first.")
    index = Path(spec.origin).parent / "static" / "index.html"
    backup = index.with_name("index.visionx-original.html")
    if args.restore:
        original = backup.read_text(encoding="utf-8")
        index.write_text(original, encoding="utf-8")
        print("Restored the original Streamlit template.")
        return
    if version("streamlit") != "1.65.0":
        raise RuntimeError("This patch targets Streamlit 1.65.0. Review it before upgrading.")
    original = index.read_text(encoding="utf-8")
    updated = patch(original)
    if updated == original:
        print("VisionX loading cover is already installed.")
        return
    # Keep the clean template when refreshing an already-installed cover.
    if MARKER not in original:
        backup.write_text(original, encoding="utf-8")
    index.write_text(updated, encoding="utf-8")
    print("Installed the VisionX loading cover.")


if __name__ == "__main__":
    main()
