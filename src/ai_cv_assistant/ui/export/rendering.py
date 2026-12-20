"""Streamlit rendering helpers for shared export downloads."""

from __future__ import annotations

import streamlit as st
from streamlit.components.v1 import html as component_html

from ai_cv_assistant.ui.export.models import ExportDownload, ExportFormat
from ai_cv_assistant.ui.export.registry import build_export_downloads


def render_export_buttons(
    *,
    kind: str,
    payload: object,
    file_stem: str | None = None,
    key_prefix: str,
    formats: tuple[ExportFormat, ...] | None = None,
) -> None:
    """Render shared export download buttons for one payload."""

    downloads = build_export_downloads(kind, payload, file_stem=file_stem, formats=formats)
    render_export_downloads(downloads, key_prefix=key_prefix)


def render_export_downloads(
    downloads: tuple[ExportDownload, ...],
    *,
    key_prefix: str,
) -> None:
    """Render a prebuilt set of shared export downloads."""

    if not downloads:
        return
    column_count = 4 if len(downloads) == 4 else len(downloads) if len(downloads) <= 2 else 2
    columns = st.columns(column_count, gap="small")
    for index, download in enumerate(downloads):
        with columns[index % column_count]:
            st.download_button(
                label=download.label,
                data=download.data,
                file_name=download.file_name,
                mime=download.mime_type,
                key=f"{key_prefix}-{download.format.value}",
                help="Download a human-facing file in this format.",
                use_container_width=True,
                type="secondary",
            )
    _inject_markdown_download_label_resizer()


def _inject_markdown_download_label_resizer() -> None:
    """Switch Markdown download labels to .md when they would wrap."""

    component_html(
        """
        <script>
        (() => {
          const win = parent;
          const doc = win.document;
          if (win.__ccMarkdownResizerDone) return;
          win.__ccMarkdownResizerDone = true;

          const shortenButton = (btn) => {
            const text = (btn.textContent || '').trim();
            if (text !== 'Markdown') return;

            // Measure if text wraps
            const style = win.getComputedStyle(btn);
            const originalHeight = btn.clientHeight;

            // Force single line and measure
            btn.style.whiteSpace = 'nowrap';
            const nowrapWidth = btn.scrollWidth;
            btn.style.whiteSpace = '';

            // If nowrap width exceeds available width, it would wrap
            if (nowrapWidth > btn.clientWidth + 5) {
              btn.textContent = '.md';
            }
          };

          const scan = () => {
            doc.querySelectorAll('button').forEach(shortenButton);
          };

          // Run repeatedly to catch buttons as they appear
          scan();
          win.setInterval(scan, 500);
          win.addEventListener('resize', scan);
        })();
        </script>
        """,
        height=0,
        width=0,
    )


__all__ = ["render_export_buttons", "render_export_downloads"]
