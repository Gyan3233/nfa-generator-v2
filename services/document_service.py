"""
Document Service — DOCX and PDF generation from NFA content.
"""
import os, logging
from datetime import datetime
from pathlib import Path

logger = logging.getLogger(__name__)
OUTPUT_DIR = os.getenv("OUTPUT_DIR", "/tmp/nfa_outputs")
Path(OUTPUT_DIR).mkdir(parents=True, exist_ok=True)


class DocumentService:

    def create_document(self, nfa: dict, event_id: str, fmt: str = "docx") -> str:
        ts      = datetime.now().strftime("%Y%m%d_%H%M%S")
        safe_id = event_id.replace("/","_").replace("\\","_")
        path    = os.path.join(OUTPUT_DIR, f"NFA_{safe_id}_{ts}.{fmt}")
        if fmt == "pdf":
            self._pdf(nfa, path)
        else:
            self._docx(nfa, path)
        logger.info(f"Document created: {path}")
        return path

    # ── DOCX ──────────────────────────────────────────────────────────────────
    def _docx(self, nfa: dict, path: str):
        from docx import Document
        from docx.shared import Pt, RGBColor, Cm
        from docx.enum.text import WD_ALIGN_PARAGRAPH
        from docx.oxml import OxmlElement
        from docx.oxml.ns import qn

        BLUE  = RGBColor(0x0A, 0x6E, 0xD1)
        DBLUE = RGBColor(0x08, 0x54, 0xA0)
        WHITE = RGBColor(0xFF, 0xFF, 0xFF)

        doc = Document()
        for sec in doc.sections:
            sec.top_margin = Cm(2); sec.bottom_margin = Cm(2)
            sec.left_margin = Cm(2.5); sec.right_margin = Cm(2.5)

        def h(text, level=0):
            p = doc.add_heading(text, level=level)
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER if level == 0 else WD_ALIGN_PARAGRAPH.LEFT
            col = DBLUE if level == 0 else BLUE
            for r in p.runs:
                r.font.color.rgb = col
                r.font.size = Pt(18 if level == 0 else 12)
            return p

        def body(text, bold=False):
            p = doc.add_paragraph()
            run = p.add_run(text)
            run.font.size = Pt(10.5)
            run.bold = bold
            return p

        def shade(cell, hex_col):
            tc = cell._tc.get_or_add_tcPr()
            shd = OxmlElement("w:shd")
            shd.set(qn("w:val"), "clear"); shd.set(qn("w:color"), "auto")
            shd.set(qn("w:fill"), hex_col)
            tc.append(shd)

        # Title
        h(f"NOTE FOR APPROVAL (NFA)", 0)
        sub = doc.add_paragraph(nfa.get("nfa_title",""))
        sub.alignment = WD_ALIGN_PARAGRAPH.CENTER
        if sub.runs: sub.runs[0].bold = True
        doc.add_paragraph(
            f"Event ID: {nfa.get('event_id')}  |  Date: {datetime.now().strftime('%d %b %Y')}  |  "
            f"Dept: {nfa.get('department')}  |  Prepared By: {nfa.get('prepared_by')}"
        ).alignment = WD_ALIGN_PARAGRAPH.CENTER

        doc.add_paragraph()

        sections = [
            ("1. Background",           nfa.get("background","")),
            ("4. Technical Evaluation", nfa.get("technical_evaluation","")),
            ("7. Justification",        nfa.get("justification","")),
        ]

        # Section 1
        h("1. Background", 2); body(nfa.get("background",""))

        # Section 2 — Participation
        h("2. Supplier Participation", 2)
        sp = nfa.get("supplier_participation", {})
        t = doc.add_table(rows=3, cols=2, style="Table Grid")
        for row, (label, val) in enumerate([
            ("Suppliers Invited", sp.get("invited","N/A")),
            ("Suppliers Participated", sp.get("participated","N/A")),
            ("Non-Responsive", sp.get("non_responsive","N/A")),
        ]):
            t.rows[row].cells[0].text = label
            t.rows[row].cells[1].text = str(val)
            t.rows[row].cells[0].paragraphs[0].runs[0].bold = True

        # Section 3 — Commercial
        doc.add_paragraph()
        h("3. Commercial Summary", 2)
        bids = nfa.get("commercial_summary", [])
        if bids:
            cols = ["Rank","Supplier","Unit Price","Total Value","Tech Score","Qualified",""]
            t2 = doc.add_table(rows=1+len(bids), cols=len(cols), style="Table Grid")
            for j, c in enumerate(cols):
                cell = t2.rows[0].cells[j]
                cell.text = c
                if cell.paragraphs[0].runs:
                    cell.paragraphs[0].runs[0].bold = True
                    cell.paragraphs[0].runs[0].font.color.rgb = WHITE
                shade(cell, "0A6ED1")
            for i, bid in enumerate(bids):
                row = t2.rows[i+1]
                curr = bid.get("currency","INR")
                vals = [
                    str(bid.get("rank",i+1)),
                    bid.get("supplier_name",""),
                    f"{curr} {bid.get('unit_price',0):,.0f}",
                    f"{curr} {bid.get('total_value',0):,.0f}",
                    str(bid.get("technical_score") or "N/A"),
                    "Yes" if bid.get("technically_qualified") else "No",
                    "← L1" if bid.get("l1_indicator") else "",
                ]
                for j, v in enumerate(vals):
                    row.cells[j].text = v
                if bid.get("l1_indicator"):
                    shade(row.cells[6], "E8F5E9")

        # Section 4
        doc.add_paragraph(); h("4. Technical Evaluation", 2)
        body(nfa.get("technical_evaluation",""))

        # Section 5
        doc.add_paragraph(); h("5. Recommendation", 2)
        rec = nfa.get("recommendation",{})
        body(f"Recommended Supplier: {rec.get('recommended_supplier','N/A')}", bold=True)
        body(rec.get("reason",""))

        # Section 6
        doc.add_paragraph(); h("6. Total Award Value", 2)
        av = nfa.get("total_award_value",{})
        body(f"{av.get('currency','INR')} {av.get('amount',0):,.0f}  ({av.get('quantity')} {av.get('unit')})", bold=True)

        # Section 7
        doc.add_paragraph(); h("7. Justification", 2)
        body(nfa.get("justification",""))

        # Section 8
        doc.add_paragraph(); h("8. Approval Request", 2)
        body(nfa.get("approval_request",""), bold=True)

        # Signatures
        doc.add_paragraph(); h("Signatures", 2)
        st = doc.add_table(rows=3, cols=3, style="Table Grid")
        for j, role in enumerate(["Prepared By","Reviewed By","Approved By"]):
            st.rows[0].cells[j].text = role
            if st.rows[0].cells[j].paragraphs[0].runs:
                st.rows[0].cells[j].paragraphs[0].runs[0].bold = True
        for j in range(3):
            st.rows[1].cells[j].text = nfa.get("prepared_by","") if j == 0 else ""
            st.rows[2].cells[j].text = "Date: ___________"

        doc.save(path)

    # ── PDF ───────────────────────────────────────────────────────────────────
    def _pdf(self, nfa: dict, path: str):
        from reportlab.lib.pagesizes import A4
        from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
        from reportlab.lib.units import cm
        from reportlab.lib import colors
        from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, HRFlowable

        BLUE  = colors.HexColor("#0A6ED1")
        DBLUE = colors.HexColor("#0854A0")
        LGREEN= colors.HexColor("#E8F5E9")

        doc = SimpleDocTemplate(path, pagesize=A4,
            topMargin=2*cm, bottomMargin=2*cm, leftMargin=2.5*cm, rightMargin=2.5*cm)
        ss  = getSampleStyleSheet()
        title_s = ParagraphStyle("T", parent=ss["Title"], textColor=DBLUE, fontSize=18)
        h2_s    = ParagraphStyle("H2", parent=ss["Heading2"], textColor=BLUE, fontSize=12)
        body_s  = ss["BodyText"]
        bold_s  = ParagraphStyle("B", parent=body_s, fontName="Helvetica-Bold")

        story = []
        def h2(t): story.append(Paragraph(t, h2_s)); story.append(Spacer(1,0.2*cm))
        def bd(t): story.append(Paragraph(t, body_s)); story.append(Spacer(1,0.2*cm))
        def sp(): story.append(Spacer(1,0.3*cm))

        story.append(Paragraph("NOTE FOR APPROVAL (NFA)", title_s))
        story.append(Paragraph(nfa.get("nfa_title",""), bold_s))
        story.append(Paragraph(
            f"Event: {nfa.get('event_id')}  |  Date: {datetime.now().strftime('%d %b %Y')}  |  "
            f"Dept: {nfa.get('department')}  |  By: {nfa.get('prepared_by')}", body_s))
        story.append(HRFlowable(width="100%", thickness=2, color=BLUE)); sp()

        h2("1. Background"); bd(nfa.get("background","")); sp()

        sp_d = nfa.get("supplier_participation",{})
        h2("2. Supplier Participation")
        t = Table([["Invited",str(sp_d.get("invited",""))],
                   ["Participated",str(sp_d.get("participated",""))],
                   ["Non-Responsive",str(sp_d.get("non_responsive",""))]],
                  colWidths=[8*cm,8*cm])
        t.setStyle(TableStyle([("GRID",(0,0),(-1,-1),0.5,colors.grey),
                                ("FONTNAME",(0,0),(0,-1),"Helvetica-Bold"),
                                ("BACKGROUND",(0,0),(0,-1),colors.HexColor("#D5E8F0"))]))
        story.append(t); sp()

        bids = nfa.get("commercial_summary",[])
        if bids:
            h2("3. Commercial Summary")
            data = [["Rank","Supplier","Unit Price","Total Value","Score","Qualified",""]]
            for b in bids:
                c = b.get("currency","INR")
                data.append([str(b.get("rank","")), b.get("supplier_name",""),
                              f"{c} {b.get('unit_price',0):,.0f}", f"{c} {b.get('total_value',0):,.0f}",
                              str(b.get("technical_score") or "N/A"),
                              "Yes" if b.get("technically_qualified") else "No",
                              "← L1" if b.get("l1_indicator") else ""])
            style = [("BACKGROUND",(0,0),(-1,0),BLUE),("TEXTCOLOR",(0,0),(-1,0),colors.white),
                     ("FONTNAME",(0,0),(-1,0),"Helvetica-Bold"),("GRID",(0,0),(-1,-1),0.5,colors.grey),
                     ("FONTSIZE",(0,0),(-1,-1),8)]
            for i,b in enumerate(bids):
                if b.get("l1_indicator"):
                    style.append(("BACKGROUND",(-1,i+1),(-1,i+1),LGREEN))
            t2 = Table(data, colWidths=[1.2*cm,5*cm,3*cm,3*cm,1.5*cm,2*cm,1.5*cm])
            t2.setStyle(TableStyle(style))
            story.append(t2); sp()

        h2("4. Technical Evaluation"); bd(nfa.get("technical_evaluation","")); sp()

        rec = nfa.get("recommendation",{})
        h2("5. Recommendation")
        story.append(Paragraph(f"<b>Recommended Supplier: {rec.get('recommended_supplier','N/A')}</b>", body_s))
        bd(rec.get("reason","")); sp()

        av = nfa.get("total_award_value",{})
        h2("6. Total Award Value")
        aw_table = Table([[f"{av.get('currency','INR')} {av.get('amount',0):,.0f}",
                           f"{av.get('quantity')} {av.get('unit')}"]],
                         colWidths=[9*cm,7*cm])
        aw_table.setStyle(TableStyle([("BACKGROUND",(0,0),(-1,-1),BLUE),
                                       ("TEXTCOLOR",(0,0),(-1,-1),colors.white),
                                       ("FONTNAME",(0,0),(-1,-1),"Helvetica-Bold"),
                                       ("FONTSIZE",(0,0),(-1,-1),14),
                                       ("ALIGN",(0,0),(-1,-1),"CENTER")]))
        story.append(aw_table); sp()

        h2("7. Justification"); bd(nfa.get("justification","")); sp()
        h2("8. Approval Request")
        story.append(Paragraph(f"<b>{nfa.get('approval_request','')}</b>", body_s)); sp()

        doc.build(story)
