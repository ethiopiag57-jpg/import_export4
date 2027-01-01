import os
import uuid
from datetime import date
from pathlib import Path
from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from .models import CountryRule, Sequence

ALLOWED_IMAGE_TYPES = {
    "image/jpeg": ".jpg",
    "image/png": ".png",
    "image/webp": ".webp",
}
ALLOWED_DOC_TYPES = {
    **ALLOWED_IMAGE_TYPES,
    "application/pdf": ".pdf",
    "text/csv": ".csv",
    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet": ".xlsx",
}
IMAGE_MAX_BYTES = 2 * 1024 * 1024
DOC_MAX_BYTES = 5 * 1024 * 1024


@transaction.atomic
def next_number(company, doc_type: str, year: int = None, prefix: str = "") -> str:
    """Thread- and process-safe document numbering using row lock."""
    target_year = year or timezone.now().year
    Sequence.objects.get_or_create(
        company=company,
        doc_type=doc_type,
        year=target_year,
        defaults={"prefix": prefix or doc_type},
    )
    seq = Sequence.objects.select_for_update().get(
        company=company, doc_type=doc_type, year=target_year
    )
    seq.last_number += 1
    seq.save(update_fields=["last_number"])
    label = seq.prefix or doc_type
    return f"{label}-{target_year}-{seq.last_number:0{seq.padding}d}"


def _detect_magic_mime(header: bytes) -> str:
    if header.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if header.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if header.startswith(b"RIFF") and header[8:12] == b"WEBP":
        return "image/webp"
    if header.startswith(b"%PDF"):
        return "application/pdf"
    if header.startswith(b"PK\x03\x04"):
        return "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    return ""


def validate_upload(uploaded_file, image_only: bool = False):
    name = (getattr(uploaded_file, "name", "") or "").lower()
    if name.endswith(".svg") or name.endswith(".svgz"):
        raise ValidationError("SVG files are not allowed.")
    content_type = (getattr(uploaded_file, "content_type", "") or "").lower()
    if "svg" in content_type:
        raise ValidationError("SVG files are not allowed.")

    allowed = ALLOWED_IMAGE_TYPES if image_only else ALLOWED_DOC_TYPES
    max_bytes = IMAGE_MAX_BYTES if image_only else DOC_MAX_BYTES

    if uploaded_file.size > max_bytes:
        mb = max_bytes // (1024 * 1024)
        raise ValidationError(f"File exceeds maximum allowed size of {mb} MB.")

    pos = uploaded_file.tell() if hasattr(uploaded_file, "tell") else 0
    header = uploaded_file.read(32)
    if hasattr(uploaded_file, "seek"):
        uploaded_file.seek(pos)

    text_head = header.lstrip().lower()
    if text_head.startswith(b"<svg") or b"<svg" in text_head:
        raise ValidationError("SVG content is not allowed.")

    detected = _detect_magic_mime(header)
    if image_only:
        if detected not in ALLOWED_IMAGE_TYPES:
            raise ValidationError("Only JPG, PNG, and WebP images are allowed.")
        return detected, ALLOWED_IMAGE_TYPES[detected]

    mime = detected or content_type
    if mime == "application/octet-stream" and name.endswith(".csv"):
        mime = "text/csv"
    if mime not in allowed:
        raise ValidationError("Unsupported file type. Allowed: JPG, PNG, WebP, PDF, CSV, XLSX.")
    return mime, allowed[mime]


def store_private_file(uploaded_file, subdir: str = "uploads", image_only: bool = False):
    mime, ext = validate_upload(uploaded_file, image_only=image_only)
    root = Path(settings.PRIVATE_MEDIA_ROOT)
    folder = root / subdir
    folder.mkdir(parents=True, exist_ok=True)
    key = f"{subdir}/{uuid.uuid4().hex}{ext}"
    dest = root / key
    with open(dest, "wb") as fh:
        for chunk in uploaded_file.chunks():
            fh.write(chunk)
    return key, mime, uploaded_file.size


def delete_private_file(file_key: str) -> None:
    if not file_key:
        return
    root = Path(settings.PRIVATE_MEDIA_ROOT).resolve()
    target = (root / file_key).resolve()
    if str(target).startswith(str(root)) and target.is_file():
        try:
            os.remove(target)
        except OSError:
            pass


def get_active_country_rules(company, country_code: str, rule_type: str, as_of: date = None):
    as_of = as_of or timezone.now().date()
    return (
        CountryRule.objects.filter(
            company=company,
            country_code=country_code.upper(),
            rule_type=rule_type,
            is_active=True,
            start_date__lte=as_of,
        )
        .exclude(end_date__lt=as_of)
        .order_by("-start_date")
    )


def render_document_pdf_bytes(html_content: str):
    """Render PDF via WeasyPrint if installed and system libs exist; else return (html_bytes, 'text/html')."""
    try:
        import weasyprint  # type: ignore

        pdf_bytes = weasyprint.HTML(string=html_content).write_pdf()
        return pdf_bytes, "application/pdf", ".pdf"
    except Exception:
        return html_content.encode("utf-8"), "text/html; charset=utf-8", ".html"
