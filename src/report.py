"""Downloadable captain's report: Excel workbook and a printable HTML page."""
from __future__ import annotations

import io
from datetime import datetime
from html import escape

import pandas as pd

from src import kpi
from src.context import Context
from src.models import speed_opt


def plan_table(ctx: Context) -> pd.DataFrame:
    """Per-leg plan with French headers."""
    plan = ctx.result.plan
    return pd.DataFrame({
        "Tronçon": plan.leg_id, "De": plan["from"], "Vers": plan["to"], "Vitesse (nœuds)": plan.speed.round(1),
        "Départ": plan.dep.dt.strftime("%d/%m %H:%M"), "Arrivée": plan.arr.dt.strftime("%d/%m %H:%M"),
        "Carburant (t)": plan.fuel_t.round(1), "CO2 (t)": plan.co2_t.round(1),
        "Coût (USD)": plan.cost_usd.round(0).astype(int), "Confort": plan.comfort.round(0).astype(int)})


def summary_table(ctx: Context) -> pd.DataFrame:
    """Headline numbers against the reference schedule."""
    tot = speed_opt.totals(ctx.result.plan, ctx.ship)
    ref = speed_opt.totals(ctx.results["S1 Référence"].plan, ctx.ship)
    rows = [("Carburant (t)", "fuel_t", 1), ("CO2 (t)", "co2_t", 0), ("Coût (USD)", "cost_usd", 0),
            ("Durée en mer (h)", "duration_h", 1), ("Confort (/100)", "comfort", 1)]
    return pd.DataFrame({"Indicateur": [r[0] for r in rows], "Plan optimisé": [round(tot[k], d) if d else int(round(tot[k])) for _, k, d in rows],
                         "Horaire de référence": [round(ref[k], d) if d else int(round(ref[k])) for _, k, d in rows]})


def alerts_table(ctx: Context) -> pd.DataFrame:
    """Alerts as a table."""
    a = pd.DataFrame(ctx.alerts) if ctx.alerts else pd.DataFrame(columns=["level", "leg_id", "text"])
    return a.rename(columns={"level": "Niveau", "leg_id": "Tronçon", "text": "Message"})


def compliance_table(ctx: Context) -> pd.DataFrame:
    c = ctx.compliance.rename(columns={"leg_id": "Tronçon", "code": "Code", "name": "Règle", "kind": "Type",
                                       "status": "Statut", "margin": "Marge", "hypothesis": "Hypothèse"})
    c["Marge"] = c["Marge"].round(2)
    c["Hypothèse"] = c["Hypothèse"].map({True: "oui", False: "non"})
    return c


def scenarios_table(ctx: Context) -> pd.DataFrame:
    c = ctx.comparison.rename(columns={"scenario": "Scénario", "fuel_t": "Carburant (t)", "cost_usd": "Coût (USD)",
                                       "cost_eur": "Coût (EUR)", "co2_t": "CO2 (t)", "duration_h": "Durée (h)",
                                       "comfort": "Confort", "risk": "Risque", "fuel_saved_pct": "Carburant économisé (%)",
                                       "co2_saved_t": "CO2 évité (t)", "extra_min": "Minutes en plus",
                                       "comfort_gain": "Gain de confort"})
    return c.round(1)


def excel_bytes(ctx: Context) -> bytes:
    """One workbook: summary, plan, alerts, compliance, scenarios."""
    buffer = io.BytesIO()
    with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
        summary_table(ctx).to_excel(writer, sheet_name="Résumé", index=False)
        plan_table(ctx).to_excel(writer, sheet_name="Plan", index=False)
        alerts_table(ctx).to_excel(writer, sheet_name="Alertes", index=False)
        compliance_table(ctx).to_excel(writer, sheet_name="Conformité", index=False)
        scenarios_table(ctx).to_excel(writer, sheet_name="Scénarios", index=False)
        for sheet in writer.book.worksheets:
            for column in sheet.columns:
                width = max(len(str(c.value)) if c.value is not None else 0 for c in column)
                sheet.column_dimensions[column[0].column_letter].width = min(48, width + 3)
    return buffer.getvalue()


def _html_table(frame: pd.DataFrame) -> str:
    return frame.to_html(index=False, border=0, classes="t", escape=True, na_rep="—")


def html_report(ctx: Context) -> str:
    """Self-contained page; use 'Print' then 'Save as PDF' in the browser."""
    tot = speed_opt.totals(ctx.result.plan, ctx.ship)
    ref = speed_opt.totals(ctx.results["S1 Référence"].plan, ctx.ship)
    lines = "".join(f"<li>{escape(line)}</li>" for line in kpi.verdict(tot, ref, ctx.result.plan, ctx.alerts))
    case = {"calm": "Calme", "storm": "Tempête extrême"}.get(ctx.params["case"], ctx.params["case"])
    return f"""<!doctype html><html lang="fr"><head><meta charset="utf-8"><title>Rapport du commandant</title><style>
body{{font-family:'Segoe UI',Arial,sans-serif;color:#14304d;max-width:960px;margin:30px auto;padding:0 20px}}
h1{{color:#153a5f;border-bottom:4px solid #1f6eb1;padding-bottom:8px}} h2{{color:#1f6eb1;margin-top:28px}}
.t{{border-collapse:collapse;width:100%;font-size:14px}} .t th{{background:#1f6eb1;color:#fff;text-align:left;padding:6px 8px}}
.t td{{padding:6px 8px;border-bottom:1px solid #d5dfea}} .meta{{color:#5f7388}} @media print{{body{{margin:0}}}}
</style></head><body><h1>Rapport du commandant · CruiseOps Graph</h1>
<p class="meta">{escape(str(ctx.ship['name']))} · cas météo : {escape(case)} · tolérance ±{ctx.params['tol_h']:g} h ·
sévérité ×{ctx.params['severity']:g} · généré le {datetime.now():%d/%m/%Y %H:%M}</p>
<h2>Verdict</h2><ul>{lines}</ul><h2>Indicateurs</h2>{_html_table(summary_table(ctx))}
<h2>Plan par tronçon</h2>{_html_table(plan_table(ctx))}
<h2>Alertes</h2>{_html_table(alerts_table(ctx)) if ctx.alerts else '<p>Aucune alerte.</p>'}
<h2>Conformité réglementaire</h2>{_html_table(compliance_table(ctx))}
<p class="meta">Données navire et ports approximatives ; plafonds Pelagos et d'approche, seuil de confort et heures calmes sont des hypothèses de modélisation.</p>
</body></html>"""
