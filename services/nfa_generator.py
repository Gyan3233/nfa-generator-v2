"""
NFA Generator Service
Calls Groq (default) or OpenAI to generate structured NFA JSON.
Falls back to rule-based generation if LLM is unavailable.
"""
import os, json, logging, httpx
from typing import Optional

logger = logging.getLogger(__name__)

LLM_PROVIDER    = os.getenv("LLM_PROVIDER", "groq")
GROQ_API_KEY    = os.getenv("GROQ_API_KEY", "")
GROQ_MODEL      = os.getenv("GROQ_MODEL", "llama3-8b-8192")
GROQ_ENDPOINT   = "https://api.groq.com/openai/v1/chat/completions"
OPENAI_API_KEY  = os.getenv("OPENAI_API_KEY", "")
OPENAI_ENDPOINT = os.getenv("OPENAI_ENDPOINT", "https://api.openai.com/v1/chat/completions")
OPENAI_MODEL    = os.getenv("OPENAI_MODEL", "gpt-4o")

SYSTEM_PROMPT ="""
You are a Senior Procurement Director and SAP Ariba sourcing expert.

Generate executive-level Notes for Approval (NFA) suitable for:

- Procurement Managers
- Directors
- Vice Presidents
- Chief Procurement Officers

Requirements:

- Return ONLY valid JSON
- No markdown
- No commentary
- No explanations
- No hallucinated suppliers
- No hallucinated pricing
- Use professional procurement language
- Highlight business value
- Highlight commercial competitiveness
- Highlight supplier capability
- Highlight risks and mitigation

Use only the supplied sourcing data.
"""

PROMPT = """Generate an enterprise Note for Approval (NFA) using ONLY the provided data.

CLIENT:
{client_name}

INDUSTRY:
{industry}

EVENT:
ID: {event_id} | Title: {event_title} | Commodity: {commodity}
Qty: {quantity} {unit} | Dept: {department} | Owner: {project_owner}
Period: {start} to {end}
Suppliers Invited: {invited}
Participated: {participated}

BIDS (sorted cheapest first — Rank 1 = L1):
{bids}

MANDATORY SECTIONS:
{sections}

SPECIAL INSTRUCTIONS:
{instructions}

IMPORTANT:
- Use executive procurement language.
- Do not mention AI.
- Do not invent supplier names or prices.
- Focus on business value, commercial competitiveness, supplier capability and risks.
- Recommendation must be suitable for Director/VP/CPO approval.

Return this exact JSON schema:

{{
  "event_id": "...",
  "nfa_title": "Note for Approval — [commodity] Procurement",

  "background": "2-3 formal sentences about this procurement",

  "supplier_participation": {{
      "invited": N,
      "participated": N,
      "non_responsive": N
  }},

  "commercial_summary": [
    {{
      "rank":1,
      "supplier_name":"...",
      "unit_price":N,
      "currency":"INR",
      "total_value":N,
      "technical_score":N,
      "technically_qualified":true,
      "l1_indicator":true
    }}
  ],

  "technical_evaluation":"Formal evaluation summary",

  "recommendation":{
      "recommended_supplier":"...",
      "reason":"Business and commercial justification"
  },

  "total_award_value":{
      "amount":N,
      "currency":"INR",
      "quantity":N,
      "unit":"..."
  },

  "justification":"Cost-effectiveness and compliance justification",

  "approval_request":"Approval request statement",

  "prepared_by":"{project_owner}",

  "department":"{department}"
}}
"""


class NFAGeneratorService:

    async def generate(self, event_data: dict,template: dict, additional_notes: Optional[str] = None) -> dict:
        prompt = self._build_prompt(event_data,template, additional_notes)
        try:
            if LLM_PROVIDER == "groq":
                raw = await self._call_groq(prompt)
            elif LLM_PROVIDER == "openai":
                raw = await self._call_openai(prompt)
            else:
                raise ValueError("No LLM configured")
            return self._parse(raw, event_data)
        except Exception as e:
            logger.warning(f"LLM call failed ({e}) — using rule-based fallback")
            return self._rule_based(event_data)

    def _build_prompt(self, d: dict, template: dict, notes: Optional[str]) -> str:
        bids = d.get("bid_summary", [])
        bid_lines = "\n".join(
            f"  Rank {i+1}: {b['supplier_name']} | INR {b['unit_price']:,.0f}/unit | "
            f"Total INR {b['total_value']:,.0f} | TechScore:{b.get('technical_score','N/A')} | "
            f"Qualified:{b['technical_qualified']}"
            + (" ← L1" if i == 0 else "")
            for i, b in enumerate(bids)
        )
        owner = d.get("project_owner", "Procurement Manager")
        dept  = d.get("department", "Procurement")
        
        sections = "\n".join(
            [f"- {s}" for s in template.get("sections", [])]
        )

        instructions = "\n".join(
            [f"- {i}" for i in template.get("prompt_instructions", [])]
        )
        

        p = PROMPT.format(

            client_name=template.get(
                "client_name",
                "Enterprise Client"
            ),

            industry=template.get(
                "industry",
                "General"
            ),

            sections=sections,

            instructions=instructions,

            event_id=d.get("event_id", "N/A"),

            event_title=d.get(
                "event_title",
                "N/A"
            ),

            commodity=d.get(
                "commodity",
                "N/A"
            ),

            quantity=d.get(
                "quantity",
                "N/A"
            ),

            unit=d.get(
                "unit",
                "Units"
            ),

            department=dept,

            project_owner=owner,

            start=d.get(
                "event_start_date",
                "N/A"
            ),

            end=d.get(
                "event_end_date",
                "N/A"
            ),

            invited=d.get(
                "suppliers_invited",
                0
                ),

            participated=d.get(
                "suppliers_participated",
                0
            ),

            bids=bid_lines

        )
        if notes:
            p += f"\n\nADDITIONAL NOTES: {notes}"
        return p

    async def _call_groq(self, prompt: str) -> str:
        if not GROQ_API_KEY:
            raise ValueError("GROQ_API_KEY not set")
        async with httpx.AsyncClient(timeout=60.0) as c:
            r = await c.post(GROQ_ENDPOINT,
                headers={"Authorization": f"Bearer {GROQ_API_KEY}", "Content-Type": "application/json"},
                json={"model": GROQ_MODEL,
                      "messages": [{"role":"system","content":SYSTEM_PROMPT},
                                   {"role":"user","content":prompt}],
                      "temperature": 0.1, "max_tokens": 2000,
                      "response_format": {"type": "json_object"}})
            r.raise_for_status()
            return r.json()["choices"][0]["message"]["content"]

    async def _call_openai(self, prompt: str) -> str:
        async with httpx.AsyncClient(timeout=60.0) as c:
            r = await c.post(OPENAI_ENDPOINT,
                headers={"Authorization": f"Bearer {OPENAI_API_KEY}", "Content-Type": "application/json"},
                json={"model": OPENAI_MODEL,
                      "messages": [{"role":"system","content":SYSTEM_PROMPT},
                                   {"role":"user","content":prompt}],
                      "temperature": 0.1,
                      "response_format": {"type": "json_object"}})
            r.raise_for_status()
            return r.json()["choices"][0]["message"]["content"]

    def _parse(self, raw: str, event_data: dict) -> dict:
        try:
            nfa = json.loads(raw)
        except json.JSONDecodeError:
            import re
            m = re.search(r"\{.*\}", raw, re.DOTALL)
            nfa = json.loads(m.group()) if m else self._rule_based(event_data)
        nfa.setdefault("event_id",    event_data.get("event_id"))
        nfa.setdefault("prepared_by", event_data.get("project_owner", "Procurement Team"))
        nfa.setdefault("department",  event_data.get("department", "Procurement"))
        return nfa

    def _rule_based(self, d: dict) -> dict:
        bids = d.get("bid_summary", [])
        rec  = d.get("recommended_supplier") or (bids[0] if bids else {})
        curr = rec.get("currency", "INR")
        return {
            "event_id":   d.get("event_id"),
            "nfa_title":  f"Note for Approval — {d.get('commodity')} Procurement",
            "background": (
                f"A competitive sourcing event was conducted via SAP Ariba Sourcing to procure "
                f"{d.get('quantity')} {d.get('unit')} of {d.get('commodity')} for the "
                f"{d.get('department')} department. The event was open for participation from "
                f"{d.get('event_start_date')} to {d.get('event_end_date')}."
            ),
            "supplier_participation": {
                "invited":       d.get("suppliers_invited", 0),
                "participated":  d.get("suppliers_participated", 0),
                "non_responsive": d.get("suppliers_invited", 0) - d.get("suppliers_participated", 0),
            },
            "commercial_summary": [
                {"rank": i+1, "supplier_name": b["supplier_name"],
                 "unit_price": b["unit_price"], "currency": b.get("currency","INR"),
                 "total_value": b["total_value"],
                 "technical_score": b.get("technical_score"),
                 "technically_qualified": b.get("technical_qualified", True),
                 "l1_indicator": i == 0}
                for i, b in enumerate(bids)
            ],
            "technical_evaluation": (
                "All participating suppliers were evaluated against mandatory technical specifications. "
                f"{sum(1 for b in bids if b.get('technical_qualified',True))} out of "
                f"{len(bids)} suppliers met all technical requirements."
            ),
            "recommendation": {
                "recommended_supplier": rec.get("supplier_name", "N/A"),
                "reason": (
                    f"{rec.get('supplier_name')} is identified as the L1 (lowest) technically "
                    f"qualified bidder with a unit price of {curr} {rec.get('unit_price',0):,.0f}, "
                    f"a total contract value of {curr} {rec.get('total_value',0):,.0f}, and a "
                    f"technical evaluation score of {rec.get('technical_score','N/A')}."
                ),
            },
            "total_award_value": {
                "amount":   rec.get("total_value", 0),
                "currency": curr,
                "quantity": d.get("quantity"),
                "unit":     d.get("unit"),
            },
            "justification": (
                f"The recommended supplier provides the most cost-effective solution at "
                f"{curr} {rec.get('unit_price',0):,.0f} per unit while meeting all "
                f"technical and delivery requirements specified in the RFQ."
            ),
            "approval_request": (
                f"Approval is requested to proceed with awarding the contract to "
                f"{rec.get('supplier_name','the recommended supplier')} at a total "
                f"value of {curr} {rec.get('total_value',0):,.0f}."
            ),
            "prepared_by": d.get("project_owner", "Procurement Manager"),
            "department":  d.get("department", "Procurement"),
        }
