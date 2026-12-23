from io import BytesIO
from inspect import signature
from unittest.mock import patch

from odoo.tests import TransactionCase, tagged
from odoo.tools.pdf import PdfFileReader


@tagged("post_install", "-at_install")
class TestLastPageMargin(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.paperformat = cls.env["report.paperformat"].create({
            "name": "Last page margin test",
            "format": "A4",
            "margin_top": 15,
            "margin_bottom": 30,
            "margin_left": 10,
            "margin_right": 10,
            "dpi": 96,
            "disable_shrinking": True,
        })
        cls.report = cls.env["ir.actions.report"].create({
            "name": "Last page margin test",
            "model": "res.partner",
            "report_type": "qweb-pdf",
            "report_name": "report_last_page_margin.test_document",
            "paperformat_id": cls.paperformat.id,
        })
        cls.env["ir.ui.view"].create({
            "name": "Last page margin test template",
            "key": cls.report.report_name,
            "type": "qweb",
            "arch": """
                <t t-name="report_last_page_margin.test_document">
                    <t t-call="web.html_container">
                        <div class="header">HEADERCHECK</div>
                        <div class="article">
                            <h1>BODYFIRST</h1>
                            <div t-if="not single" style="page-break-before: always;">
                                <p>BODYLAST</p>
                            </div>
                        </div>
                        <div class="footer">
                            <a href="https://example.invalid/footer">FOOTERCHECK</a>
                            <span class="page"/>/<span class="topage"/>
                        </div>
                    </t>
                </t>
            """,
        })

    def _render(self, **data):
        report_model = self.env["ir.actions.report"].with_context(force_report_rendering=True)
        pdf, _format = report_model._render_qweb_pdf(self.report, data=data)
        return PdfFileReader(BytesIO(pdf))

    def _footer_y(self, page):
        extract_text = getattr(page, "extract_text", None)
        if extract_text is None or "visitor_text" not in signature(extract_text).parameters:
            return None
        positions = []

        def record_position(text, page_matrix, text_matrix, font, size):
            if "FOOTERCHECK" in text:
                positions.append(
                    text_matrix[4] * page_matrix[1] + text_matrix[5] * page_matrix[3] + page_matrix[5]
                )

        extract_text(visitor_text=record_position)
        self.assertEqual(len(positions), 1)
        return positions[0]

    def test_footer_on_every_page_with_different_margins(self):
        if self.report.get_wkhtmltopdf_state() in ("install", "upgrade"):
            self.skipTest("Requires wkhtmltopdf with PDF headers and footers")
        standard = self._render()
        self.assertEqual(len(standard.pages), 2)
        self.assertTrue(all("FOOTERCHECK" in page.extractText() for page in standard.pages))

        self.paperformat.last_page_bottom_margin_only = True
        custom = self._render()
        self.assertEqual(len(custom.pages), 2)
        first_text, last_text = (page.extractText() for page in custom.pages)
        self.assertIn("BODYFIRST", first_text)
        self.assertIn("BODYLAST", last_text)
        self.assertIn("HEADERCHECK", first_text)
        self.assertIn("HEADERCHECK", last_text)
        self.assertEqual(first_text.count("FOOTERCHECK"), 1)
        self.assertEqual(last_text.count("FOOTERCHECK"), 1)
        self.assertIn("1/2", "".join(first_text.split()))
        self.assertIn("2/2", "".join(last_text.split()))
        self.assertIn("/Outlines", custom.trailer["/Root"])
        self.assertEqual(custom.pages[-1]["/Contents"]["/Filter"], "/FlateDecode")
        for page in custom.pages:
            for reference in page.get("/Annots", []):
                uri = reference.getObject().get("/A", {}).get("/URI", "")
                self.assertFalse(uri.startswith("https://odoo.invalid/"))
        last_footer_y = self._footer_y(custom.pages[-1])
        if last_footer_y is not None:
            self.assertAlmostEqual(
                last_footer_y - self._footer_y(custom.pages[0]), 20 * 72 / 25.4, delta=1,
            )

        self.paperformat.margin_bottom = 45
        single = self._render(single=True)
        self.assertEqual(len(single.pages), 1)
        self.assertIn("1/1", "".join(single.pages[0].extractText().split()))
        if last_footer_y is not None:
            self.assertAlmostEqual(
                self._footer_y(single.pages[0]) - last_footer_y, 15 * 72 / 25.4, delta=1,
            )

    def test_missing_marker_skips_unchanged_render(self):
        if self.report.get_wkhtmltopdf_state() in ("install", "upgrade"):
            self.skipTest("Requires wkhtmltopdf with PDF headers and footers")
        self.paperformat.last_page_bottom_margin_only = True
        report_class = type(self.env["ir.actions.report"])
        add_reserve = report_class._last_margin_body_with_reserve
        remove_marker = report_class._last_margin_remove_marker
        page_breaks = []

        def track_reserve(report, body, height_mm, marker, new_page=False):
            page_breaks.append(new_page)
            return add_reserve(report, body, height_mm, marker, new_page=new_page)

        def hide_first_marker(report, page, marker):
            bounds = remove_marker(report, page, marker)
            return bounds if len(page_breaks) > 1 else None

        with patch.object(report_class, "_last_margin_body_with_reserve", track_reserve), patch.object(
            report_class, "_last_margin_remove_marker", hide_first_marker,
        ):
            pdf = self._render(single=True)

        self.assertEqual(page_breaks, [False, True])
        self.assertEqual(len(pdf.pages), 2)
        self.assertEqual(pdf.pages[0].extractText().count("FOOTERCHECK"), 1)
        self.assertEqual(pdf.pages[-1].extractText().count("FOOTERCHECK"), 1)
