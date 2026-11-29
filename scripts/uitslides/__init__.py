"""UIT academic slide deck builder.

Deterministic renderer that turns a small JSON deck spec into a .pptx using the
UIT academic baseline style: white background, Arial everywhere, #236BB6 bold
titles, black body text, a single UIT logo on the cover, page numbers on every
following slide.
"""

__version__ = "1.1.0"

__all__ = ["theme", "measure", "ooxml", "spec", "builder", "extract", "audit", "render"]