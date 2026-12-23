from io import BytesIO
from uuid import uuid4

from lxml import etree, html

from odoo import _, api, models
from odoo.exceptions import UserError
from odoo.tools.pdf import PdfFileReader, PdfFileWriter, NameObject


POINTS_PER_MM = 72 / 25.4
BOTTOM_MARGIN_ARG = "data-report-margin-bottom"


class IrActionsReport(models.Model):
    _inherit = "ir.actions.report"

    @api.model
    def _run_wkhtmltopdf(
        self, bodies, report_ref=False, header=None, footer=None, landscape=False,
        specific_paperformat_args=None, set_viewport_size=False,
    ):
        paperformat = (
            self._get_report(report_ref).get_paperformat() if report_ref else self.get_paperformat()
        )
        render = super()._run_wkhtmltopdf
        render_options = {
            "report_ref": report_ref,
            "landscape": landscape,
            "set_viewport_size": set_viewport_size,
        }
        if not paperformat.last_page_bottom_margin_only or not bodies:
            return render(
                bodies, header=header, footer=footer,
                specific_paperformat_args=specific_paperformat_args, **render_options,
            )

        first_margin = paperformat.other_pages_bottom_margin
        last_margin = paperformat.margin_bottom
        base_args = dict(specific_paperformat_args or {})
        first_args = {**base_args, BOTTOM_MARGIN_ARG: str(first_margin)}
        last_args = {**base_args, BOTTOM_MARGIN_ARG: str(last_margin)}
        reserve_mm = last_margin - first_margin
        if not reserve_mm:
            return render(
                bodies, header=header, footer=footer,
                specific_paperformat_args=last_args, **render_options,
            )

        earlier_footer = self._last_margin_footer_before_last_page(footer)
        # Measure the reserve in the PDF to account for wkhtmltopdf smart shrinking.
        marker = f"https://odoo.invalid/{uuid4().hex}"
        initial_reserve_mm = reserve_mm
        required_top = last_margin * POINTS_PER_MM
        required_height = reserve_mm * POINTS_PER_MM
        for attempt in range(3):
            if attempt == 1 and reserve_mm == initial_reserve_mm:
                continue
            marked_body = self._last_margin_body_with_reserve(
                bodies[-1], reserve_mm, marker, new_page=attempt == 2,
            )
            reader = PdfFileReader(BytesIO(render(
                [*bodies[:-1], marked_body], header=header, footer=earlier_footer,
                specific_paperformat_args=first_args, **render_options,
            )))
            last_page = reader.pages[-1]
            bounds = self._last_margin_remove_marker(last_page, marker)
            marker_on_earlier_page = any(
                self._last_margin_remove_marker(page, marker) is not None
                for page in reader.pages[:-1]
            )
            if bounds and not marker_on_earlier_page and bounds[1] >= required_top - 0.5:
                break
            measured_height = bounds[1] - bounds[0] if bounds else 0
            if measured_height and not marker_on_earlier_page:
                reserve_mm = max(reserve_mm + 1, reserve_mm * required_height / measured_height + 1)
        else:
            raise UserError(_("The PDF engine could not reserve the last page bottom margin."))

        last_footer = self._last_margin_footer_for_page(footer, len(bodies) - 1, len(reader.pages))
        if last_footer:
            # wkhtmltopdf omits the footer when the body has no layout content.
            footer_pdf = PdfFileReader(BytesIO(render(
                ['<!DOCTYPE html><html><body><div style="height:1px"></div></body></html>'],
                footer=last_footer, specific_paperformat_args=last_args, **render_options,
            )))
            last_page.mergePage(footer_pdf.pages[0])
            # Merging creates a decoded content stream. Compress only the modified page.
            contents_key = NameObject("/Contents")
            contents = last_page[contents_key]
            flate_encode = getattr(contents, "flate_encode", None) or contents.flateEncode
            last_page[contents_key] = flate_encode()

        # Keep wkhtmltopdf's outlines and destinations for Odoo's report stream splitting.
        # Older PyPDF2 versions flatten pages into separate dictionaries when reading.
        page_ref = getattr(last_page, "indirect_reference", None) or last_page.indirectRef
        original_page = page_ref.getObject()
        if "/Annots" not in last_page:
            original_page.pop(NameObject("/Annots"), None)
        original_page.update(last_page)
        writer = PdfFileWriter()
        writer.cloneDocumentFromReader(reader)
        with BytesIO() as result:
            writer.write(result)
            return result.getvalue()

    @api.model
    def _last_margin_body_with_reserve(self, body, height_mm, marker, new_page=False):
        document = html.document_fromstring(body)
        wrapper = etree.SubElement(document.find("body"), "div")
        wrapper.set("style", (
            "clear:both; margin:0; padding:0; line-height:0; page-break-inside:avoid;"
            + ("page-break-before:always;" if new_page else "")
        ))
        reserve = etree.SubElement(wrapper, "a", href=marker)
        reserve.set("style", (
            "display:inline-block; vertical-align:top; width:2px; margin:0; padding:0;"
            "border:0; page-break-inside:avoid; font-size:1px; color:transparent;"
            f"height:{height_mm:.4f}mm; text-decoration:none;"
        ))
        reserve.text = "\u00a0"
        return html.tostring(document, encoding="unicode", doctype="<!DOCTYPE html>")

    @api.model
    def _last_margin_remove_marker(self, page, marker):
        annotations_ref = page.get("/Annots")
        if annotations_ref is None:
            return None
        annotations = annotations_ref.getObject()
        marker_bounds = []
        page_bottom = float(page.mediaBox[1])
        for annotation_ref in list(annotations):
            annotation = annotation_ref.getObject()
            if annotation.get("/A", {}).get("/URI") == marker:
                annotations.remove(annotation_ref)
                rect = annotation["/Rect"]
                marker_bounds.append((float(rect[1]) - page_bottom, float(rect[3]) - page_bottom))
        if not annotations:
            del page[NameObject("/Annots")]
        if marker_bounds:
            return min(bottom for bottom, top in marker_bounds), max(top for bottom, top in marker_bounds)
        return None

    @api.model
    def _last_margin_footer_before_last_page(self, footer):
        if not footer:
            return None
        document = html.document_fromstring(footer)
        body = document.find("body")
        onload = body.get("onload", "")
        body.set("onload", (
            r"var page = location.search.match(/[?&]page=(\d+)/); "
            r"var last = location.search.match(/[?&]topage=(\d+)/); "
            "if (page && last && page[1] === last[1]) { document.body.style.display = 'none'; } "
            f"else {{ {onload} }}"
        ))
        return html.tostring(document, encoding="unicode", doctype="<!DOCTYPE html>")

    @api.model
    def _last_margin_footer_for_page(self, footer, body_index, page_count):
        if not footer:
            return None
        document = html.document_fromstring(footer)
        containers = document.xpath("//*[@id='minimal_layout_report_footers']")
        if containers:
            container = containers[0]
            if body_index >= len(container):
                return None
            selected = container[body_index]
            for child in list(container):
                if child is not selected:
                    container.remove(child)
        for element in document.xpath(
            "//*[contains(concat(' ', normalize-space(@class), ' '), ' page ') or "
            "contains(concat(' ', normalize-space(@class), ' '), ' topage ')]"
        ):
            element.set("class", " ".join(
                name for name in element.get("class").split() if name not in ("page", "topage")
            ))
            element.text = str(page_count)
        return html.tostring(document, encoding="unicode", doctype="<!DOCTYPE html>")
