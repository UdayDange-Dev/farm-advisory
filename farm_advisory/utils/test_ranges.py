"""Soil and irrigation-water test ratings: the v5 client reference (SOILREF, WATERREF,
``evalRef``, ``testFlags``, ``testAdvice``) on the server.

A band is ``(upper, en, mr, tone)``: a value rates in the first band whose ``upper`` it is
*below* (``value < upper``), exactly as v5's ``evalRef``. Tones: ``ok`` normal, ``warn``
watch, ``bad`` needs action.

Sources (as cited in v5):
* Soil: ICAR soil-fertility rating (ICAR-STCR) and ICAR critical limits for micronutrients;
  free lime is a general guideline.
* Water: ICAR-CSSRI / AICRP irrigation-water classes (EC, SAR, RSC; TDS derived as EC × 640);
  pH, bicarbonate, chloride and boron from FAO; hardness and iron from drip guidelines.

These are GENERAL ranges: crop-specific limits and the laboratory report take priority.
Products and doses are never chosen here.

"Not tested": a blank Float is stored as 0, so 0 means "not entered". Labs report a value
below the detection limit (e.g. "< 0.01"), not 0, so nothing real is lost. RSC may be
negative (calcium and magnesium exceed carbonate + bicarbonate); a negative RSC is a value
and rates "Good".
"""

from frappe.utils import escape_html, flt

from farm_advisory.utils.i18n import tr

INF = 1e9
LOW = ("Low (deficit)", "कमी (तूट)")
MOD = ("Moderate", "मध्यम")
HIGH = ("High", "जास्त")
DEFICIENT = ("Deficient", "तूट")
SUFFICIENT = ("Sufficient", "पुरेसे")
GOOD = ("Good", "चांगले")
MARGINAL = ("Marginal", "सीमारेषा")
NO_RESTRICTION = ("No restriction", "निर्बंध नाही")
SLIGHT_MOD = ("Slight to moderate restriction", "सौम्य ते मध्यम निर्बंध")
SEVERE = ("Severe restriction", "तीव्र निर्बंध")
SALINE = ("Saline", "क्षारयुक्त")
TONES = ("ok", "warn", "bad")


def B(upper, label, tone):
	return (upper, label[0], label[1], tone)


def R(key, field, label, unit, source, normal, bands):
	return {"k": key, "field": field, "l": label, "u": unit, "s": source, "r": normal, "b": bands}


SOIL = [
	R(
		"ph",
		"soil_t_ph",
		("Soil pH", "मातीचा pH"),
		"",
		"ICAR",
		(
			"<6.0 acidic · 6.0–8.0 normal · 8.0–8.5 moderately alkaline · >8.5 strongly alkaline",
			"<6.0 आम्लधर्मी · 6.0–8.0 सामान्य · 8.0–8.5 मध्यम आम्लारी · >8.5 तीव्र आम्लारी",
		),
		[
			B(6, ("Low – acidic", "कमी – आम्लधर्मी"), "warn"),
			B(8.01, ("Normal", "सामान्य"), "ok"),
			B(8.51, ("High – moderately alkaline", "जास्त – मध्यम आम्लारी"), "warn"),
			B(INF, ("Very high – strongly alkaline", "अतिजास्त – तीव्र आम्लारी"), "bad"),
		],
	),
	R(
		"ec",
		"soil_t_ec",
		("EC (1:2)", "EC (1:2)"),
		"dS/m",
		"ICAR",
		(
			"<1 normal · 1–2 critical for germination · 2–3 critical for growth of sensitive crops · >3 injurious",
			"<1 सामान्य · 1–2 उगवणीसाठी धोकादायक · 2–3 संवेदनशील पिकांची वाढ बाधित · >3 हानिकारक",
		),
		[
			B(1, ("Normal", "सामान्य"), "ok"),
			B(2, ("Moderate – germination affected", "मध्यम – उगवण बाधित"), "warn"),
			B(3, ("High – sensitive crops affected", "जास्त – संवेदनशील पिके बाधित"), "bad"),
			B(INF, ("Very high – injurious", "अतिजास्त – हानिकारक"), "bad"),
		],
	),
	R(
		"oc",
		"soil_t_oc",
		("Organic carbon", "सेंद्रिय कर्ब"),
		"%",
		"ICAR",
		("<0.50 low · 0.50–0.75 medium · >0.75 high", "<0.50 कमी · 0.50–0.75 मध्यम · >0.75 जास्त"),
		[B(0.5, LOW, "bad"), B(0.75, MOD, "warn"), B(INF, ("High (good)", "जास्त (चांगले)"), "ok")],
	),
	R(
		"n",
		"soil_t_n",
		("Available N", "उपलब्ध नत्र"),
		"kg/ha",
		"ICAR",
		("<280 low · 280–560 medium · >560 high", "<280 कमी · 280–560 मध्यम · >560 जास्त"),
		[B(280, LOW, "bad"), B(560, MOD, "warn"), B(INF, HIGH, "ok")],
	),
	R(
		"p",
		"soil_t_p",
		("Available P (Olsen)", "उपलब्ध स्फुरद (Olsen)"),
		"kg/ha",
		"ICAR",
		("<10 low · 10–25 medium · >25 high", "<10 कमी · 10–25 मध्यम · >25 जास्त"),
		[B(10, LOW, "bad"), B(25, MOD, "warn"), B(INF, HIGH, "ok")],
	),
	R(
		"k",
		"soil_t_k",
		("Available K", "उपलब्ध पालाश"),
		"kg/ha",
		"ICAR",
		("<120 low · 120–280 medium · >280 high", "<120 कमी · 120–280 मध्यम · >280 जास्त"),
		[B(120, LOW, "bad"), B(280, MOD, "warn"), B(INF, HIGH, "ok")],
	),
	R(
		"s",
		"soil_t_s",
		("Available sulphur", "उपलब्ध गंधक"),
		"ppm",
		"ICAR",
		("<10 deficient · ≥10 sufficient", "<10 तूट · ≥10 पुरेसे"),
		[B(10, DEFICIENT, "bad"), B(INF, SUFFICIENT, "ok")],
	),
	R(
		"zn",
		"soil_t_zn",
		("Zinc (DTPA)", "जस्त (DTPA)"),
		"ppm",
		"ICAR",
		("<0.6 deficient · ≥0.6 sufficient", "<0.6 तूट · ≥0.6 पुरेसे"),
		[B(0.6, DEFICIENT, "bad"), B(INF, SUFFICIENT, "ok")],
	),
	R(
		"fe",
		"soil_t_fe",
		("Iron (DTPA)", "लोह (DTPA)"),
		"ppm",
		"ICAR",
		("<4.5 deficient · ≥4.5 sufficient", "<4.5 तूट · ≥4.5 पुरेसे"),
		[B(4.5, DEFICIENT, "bad"), B(INF, SUFFICIENT, "ok")],
	),
	R(
		"mn",
		"soil_t_mn",
		("Manganese (DTPA)", "मंगल (DTPA)"),
		"ppm",
		"ICAR",
		("<1.0 deficient · ≥1.0 sufficient", "<1.0 तूट · ≥1.0 पुरेसे"),
		[B(1, DEFICIENT, "bad"), B(INF, SUFFICIENT, "ok")],
	),
	R(
		"cu",
		"soil_t_cu",
		("Copper (DTPA)", "तांबे (DTPA)"),
		"ppm",
		"ICAR",
		("<0.2 deficient · ≥0.2 sufficient", "<0.2 तूट · ≥0.2 पुरेसे"),
		[B(0.2, DEFICIENT, "bad"), B(INF, SUFFICIENT, "ok")],
	),
	R(
		"b",
		"soil_t_b",
		("Boron (hot water)", "बोरॉन (गरम पाणी)"),
		"ppm",
		"ICAR",
		("<0.5 deficient · ≥0.5 sufficient", "<0.5 तूट · ≥0.5 पुरेसे"),
		[B(0.5, DEFICIENT, "bad"), B(INF, SUFFICIENT, "ok")],
	),
	R(
		"caco3",
		"soil_t_caco3",
		("Free lime (CaCO₃)", "चुनखडी (CaCO₃)"),
		"%",
		"General",
		("<5 low · 5–10 moderate · >10 high (calcareous)", "<5 कमी · 5–10 मध्यम · >10 जास्त (चुनखडीयुक्त)"),
		[
			B(5, ("Low", "कमी"), "ok"),
			B(10, MOD, "warn"),
			B(INF, ("High – Fe/Zn/P lock-up risk", "जास्त – Fe/Zn/P अडकण्याचा धोका"), "bad"),
		],
	),
]

WATER = [
	R(
		"ph",
		"water_ph",
		("Water pH", "पाण्याचा pH"),
		"",
		"FAO",
		("6.5–8.4 normal (not a primary ICAR criterion)", "6.5–8.4 सामान्य (ICAR चा मुख्य निकष नाही)"),
		[B(6.5, ("Low", "कमी"), "warn"), B(8.41, ("Normal", "सामान्य"), "ok"), B(INF, HIGH, "warn")],
	),
	R(
		"ec",
		"water_ec",
		("EC", "EC"),
		"dS/m",
		"ICAR-CSSRI",
		("<2 good · 2–4 marginally saline · >4 saline", "<2 चांगले · 2–4 सीमारेषा क्षारयुक्त · >4 क्षारयुक्त"),
		[B(2, GOOD, "ok"), B(4.01, ("Marginally saline", "सीमारेषा क्षारयुक्त"), "warn"), B(INF, SALINE, "bad")],
	),
	R(
		"tds",
		"water_tds",
		("TDS (≈ EC × 640)", "TDS (≈ EC × 640)"),
		"mg/L",
		"ICAR-CSSRI (derived)",
		("<1280 good · 1280–2560 marginal · >2560 saline", "<1280 चांगले · 1280–2560 सीमारेषा · >2560 क्षारयुक्त"),
		[B(1280, GOOD, "ok"), B(2561, MARGINAL, "warn"), B(INF, SALINE, "bad")],
	),
	R(
		"sar",
		"water_sar",
		("SAR (sodium hazard)", "SAR (सोडियम धोका)"),
		"",
		"ICAR-CSSRI",
		("<10 good · ≥10 high SAR", "<10 चांगले · ≥10 जास्त SAR"),
		[B(10, GOOD, "ok"), B(INF, ("High SAR – sodicity risk", "जास्त SAR – चोपण धोका"), "bad")],
	),
	R(
		"rsc",
		"water_rsc",
		("RSC", "RSC"),
		"meq/L",
		"ICAR-CSSRI",
		("<2.5 good · 2.5–4 marginally alkali · >4 alkali", "<2.5 चांगले · 2.5–4 सीमारेषा · >4 क्षारयुक्त (अल्कली)"),
		[
			B(2.5, GOOD, "ok"),
			B(4.01, ("Marginally alkali", "सीमारेषा अल्कली"), "warn"),
			B(INF, ("Alkali", "अल्कली"), "bad"),
		],
	),
	R(
		"hco3",
		"water_bicarbonate",
		("Bicarbonate", "बायकार्बोनेट"),
		"mg/L",
		"FAO",
		("<90 none · 90–500 slight–moderate · >500 severe", "<90 नाही · 90–500 सौम्य–मध्यम · >500 तीव्र"),
		[B(90, NO_RESTRICTION, "ok"), B(501, SLIGHT_MOD, "warn"), B(INF, SEVERE, "bad")],
	),
	R(
		"cl",
		"water_chloride",
		("Chloride", "क्लोराईड"),
		"mg/L",
		"FAO",
		("<140 none · 140–350 slight–moderate · >350 severe", "<140 नाही · 140–350 सौम्य–मध्यम · >350 तीव्र"),
		[B(140, NO_RESTRICTION, "ok"), B(351, SLIGHT_MOD, "warn"), B(INF, SEVERE, "bad")],
	),
	R(
		"b",
		"water_boron",
		("Boron", "बोरॉन"),
		"mg/L",
		"FAO",
		("<0.7 none · 0.7–3.0 slight–moderate · >3.0 severe", "<0.7 नाही · 0.7–3.0 सौम्य–मध्यम · >3.0 तीव्र"),
		[B(0.7, NO_RESTRICTION, "ok"), B(3.01, SLIGHT_MOD, "warn"), B(INF, SEVERE, "bad")],
	),
	R(
		"hard",
		"water_hardness",
		("Hardness (CaCO₃)", "कठीणता (CaCO₃)"),
		"mg/L",
		"Drip guideline",
		(
			"<75 soft · 75–150 moderate · 150–300 hard · >300 very hard",
			"<75 मऊ · 75–150 मध्यम · 150–300 कठीण · >300 अतिकठीण",
		),
		[
			B(75, ("Soft", "मऊ"), "ok"),
			B(150, MOD, "ok"),
			B(300, ("Hard – scaling risk", "कठीण – साचण्याचा धोका"), "warn"),
			B(INF, ("Very hard – clogging risk", "अतिकठीण – चोकअप धोका"), "bad"),
		],
	),
	R(
		"fe",
		"water_iron",
		("Iron (drip clogging)", "लोह (ठिबक चोकअप)"),
		"mg/L",
		"Drip guideline",
		("<0.2 low risk · 0.2–1.5 moderate · >1.5 severe", "<0.2 कमी धोका · 0.2–1.5 मध्यम · >1.5 तीव्र"),
		[
			B(0.2, ("Low risk", "कमी धोका"), "ok"),
			B(1.51, ("Moderate risk", "मध्यम धोका"), "warn"),
			B(INF, ("Severe clogging risk", "तीव्र चोकअप धोका"), "bad"),
		],
	),
]

GROUPS = (("soil", SOIL, ("Soil", "माती")), ("water", WATER, ("Water", "पाणी")))
SOIL_FIELDS = tuple(r["field"] for r in SOIL)
WATER_FIELDS = tuple(r["field"] for r in WATER)


# --------------------------------------------------------------------------- #
def value(doc, field):
	"""The entered value, or None when not tested (blank / 0)."""
	v = flt(doc.get(field))
	return v if v else None


def rate(ref, v):
	"""v5 ``evalRef``: ``{"en", "mr", "tone"}`` or None when not entered."""
	if v is None:
		return None
	for upper, en, mr, tone in ref["b"]:
		if v < upper:
			return {"en": en, "mr": mr, "tone": tone}
	return None


def flags(doc):
	"""v5 ``testFlags``: one entry per entered parameter, soil first."""
	out = []
	for group, refs, glabel in GROUPS:
		for ref in refs:
			v = value(doc, ref["field"])
			ev = rate(ref, v)
			if ev:
				out.append({"group": group, "glabel": glabel, "ref": ref, "value": v, **ev})
	return out


def counts(doc):
	fl = flags(doc)
	return {t: sum(1 for x in fl if x["tone"] == t) for t in TONES}


def advice(doc):
	"""v5 ``testAdvice``: ``[(en, mr)]`` rule-based lines, in the v5 order."""
	g = {f"soil_{r['k']}": value(doc, r["field"]) for r in SOIL}
	g.update({f"water_{r['k']}": value(doc, r["field"]) for r in WATER})
	gt = lambda k, x: g[k] is not None and g[k] > x  # noqa: E731
	ge = lambda k, x: g[k] is not None and g[k] >= x  # noqa: E731
	out = []
	if gt("soil_ph", 8) or gt("soil_caco3", 10):
		out.append(
			(
				"Alkaline / calcareous soil: Fe, Zn, Mn and P availability can be restricted. Check leaf symptoms; micronutrient correction on agronomist advice.",
				"आम्लारी / चुनखडीयुक्त जमीन: Fe, Zn, Mn व P ची उपलब्धता कमी होऊ शकते. पानांची लक्षणे तपासा; सूक्ष्म अन्नद्रव्य सुधारणा तज्ज्ञ सल्ल्याने.",
			)
		)
	if ge("soil_ec", 2) or ge("water_ec", 2):
		out.append(
			(
				"Salinity risk: plan leaching with good-quality water where drainage allows, and choose fertilizer forms carefully.",
				"क्षारतेचा धोका: निचरा असल्यास चांगल्या पाण्याने लीचिंग; खत प्रकार काळजीपूर्वक निवडा.",
			)
		)
	if ge("water_hco3", 90) or ge("water_rsc", 2.5):
		out.append(
			(
				"Bicarbonate / RSC elevated: drip clogging and iron / zinc lock-up risk. Consider acid treatment of irrigation water after lab guidance.",
				"बायकार्बोनेट / RSC जास्त: ठिबक चोकअप व लोह / जस्त अडकण्याचा धोका. प्रयोगशाळा मार्गदर्शनानंतर पाण्याचे आम्लीकरण विचारा.",
			)
		)
	if ge("water_sar", 10):
		out.append(
			(
				"High SAR: consider gypsum / calcium source to protect soil structure, based on soil test.",
				"जास्त SAR: माती चाचणीनुसार जिप्सम / कॅल्शियम स्रोत विचारात घ्या.",
			)
		)
	if ge("water_fe", 0.2) or ge("water_hard", 150):
		out.append(
			(
				"Iron / hardness: clogging risk in drip. Service filters and flush laterals regularly; consider an irrigation audit.",
				"लोह / कठीणता: ठिबकमध्ये चोकअपचा धोका. फिल्टर सर्व्हिस व लॅटरल फ्लशिंग नियमित करा; सिंचन ऑडिट विचारा.",
			)
		)
	if g["soil_oc"] is not None and g["soil_oc"] < 0.5:
		out.append(
			(
				"Low organic carbon: build organic matter (FYM / compost, mulching, bio-inputs).",
				"सेंद्रिय कर्ब कमी: शेणखत / कंपोस्ट, आच्छादन, जैविक निविष्ठा वापरा.",
			)
		)
	for k in ("n", "p", "k"):
		ev = rate(next(r for r in SOIL if r["k"] == k), g[f"soil_{k}"])
		if ev and ev["tone"] == "bad":
			out.append(
				(
					f"{k.upper()} is low: fertilizer programme to follow crop stage and yield target (agronomist sets quantity).",
					f"{k.upper()} कमी: खत कार्यक्रम पीक अवस्था व उत्पादन लक्ष्यानुसार (प्रमाण तज्ज्ञ ठरवतात).",
				)
			)
	return out


def reference(lang):
	"""The rows of the v5 test tables, for the form to build its input table once."""
	return [
		{
			"group": group,
			"field": ref["field"],
			"label": tr(*ref["l"], lang),
			"unit": ref["u"],
			"normal": tr(*ref["r"], lang),
			"source": ref["s"],
		}
		for group, refs, _g in GROUPS
		for ref in refs
	]


def results(doc, lang):
	"""``{field: {"label", "tone"}}`` for every entered value (the form's result chips)."""
	return {x["ref"]["field"]: {"label": tr(x["en"], x["mr"], lang), "tone": x["tone"]} for x in flags(doc)}


def apply(doc):
	c = counts(doc)
	doc.tests_normal, doc.tests_watch, doc.tests_action = c["ok"], c["warn"], c["bad"]


# --------------------------------------------------------------------------- #
# HTML (escaped; the only user input shown is the numeric value)
# --------------------------------------------------------------------------- #
def _num(v):
	return f"{v:g}"


def chip(ev, lang):
	if not ev:
		return '<span class="fa-cc-chip">—</span>'
	return f'<span class="fa-cc-chip {ev["tone"]}">{escape_html(tr(ev["en"], ev["mr"], lang))}</span>'


def table_html(doc, group, lang):
	"""The v5 test table's read-only side: parameter · your value · result + normal range."""
	refs = SOIL if group == "soil" else WATER
	e = escape_html
	head = (
		f"<tr><th>{e(tr('Parameter', 'घटक', lang))}</th><th>{e(tr('Your value', 'तुमचे मूल्य', lang))}</th>"
		f"<th>{e(tr('Result · Normal range', 'निकाल · सामान्य श्रेणी', lang))}</th></tr>"
	)
	rows = []
	for ref in refs:
		v = value(doc, ref["field"])
		unit = f" ({e(ref['u'])})" if ref["u"] else ""
		rows.append(
			f"<tr><td><b>{e(tr(*ref['l'], lang))}</b>{unit}</td><td>{_num(v) if v is not None else '—'}</td>"
			f'<td>{chip(rate(ref, v), lang)}<div class="fa-cc-sub">{e(tr("Normal range", "सामान्य श्रेणी", lang))}: '
			f"{e(tr(*ref['r'], lang))}{unit}<br><i>{e(tr('Reference', 'संदर्भ', lang))}: {e(ref['s'])}</i></div></td></tr>"
		)
	return f'<div class="fa-cc"><table class="fa-cc-tests">{head}{"".join(rows)}</table></div>'


def summary_html(doc, lang):
	"""v5 ``testSummaryHTML``: counts, the flagged parameters, then the advice."""
	e = escape_html
	fl = flags(doc)
	if not fl:
		return f'<div class="fa-cc"><div class="fa-cc-note">{e(tr("No values entered yet.", "अजून मूल्ये भरलेली नाहीत.", lang))}</div></div>'
	c = {t: sum(1 for x in fl if x["tone"] == t) for t in TONES}

	def items(tone):
		return "".join(
			f'<span class="fa-cc-chip {tone}">{e(tr(*x["glabel"], lang))}: {e(tr(*x["ref"]["l"], lang))} '
			+ f"{_num(x['value'])} – {e(tr(x['en'], x['mr'], lang))}</span>"
			for x in fl
			if x["tone"] == tone
		)

	parts = [
		'<div class="fa-cc"><div>'
		+ f'<span class="fa-cc-chip ok">{c["ok"]} {e(tr("normal", "सामान्य", lang))}</span>'
		+ f'<span class="fa-cc-chip warn">{c["warn"]} {e(tr("watch", "निरीक्षण", lang))}</span>'
		+ f'<span class="fa-cc-chip bad">{c["bad"]} {e(tr("action", "उपाय", lang))}</span></div>'
	]
	if c["bad"]:
		parts.append(
			f'<div class="fa-cc-sub">{e(tr("Needs action", "उपाय आवश्यक", lang))}</div>{items("bad")}'
		)
	if c["warn"]:
		parts.append(f'<div class="fa-cc-sub">{e(tr("Watch", "निरीक्षण", lang))}</div>{items("warn")}')
	adv = advice(doc)
	if adv:
		parts.append("<ul>" + "".join(f"<li>{e(tr(en, mr, lang))}</li>" for en, mr in adv) + "</ul>")
	parts.append(f'<div class="fa-cc-note warn">{e(tr(DISCLAIMER[0], DISCLAIMER[1], lang))}</div></div>')
	return "".join(parts)


DISCLAIMER = (
	"Normal ranges are general ICAR reference limits. Crop-specific limits and the lab report take priority. Products and doses are always set by the agronomist.",
	"सामान्य श्रेणी सर्वसाधारण ICAR संदर्भ आहेत. पिकानुसार मर्यादा व प्रयोगशाळा अहवाल प्राधान्याने मानावे. उत्पादने व मात्रा नेहमी तज्ज्ञ ठरवतात.",
)
