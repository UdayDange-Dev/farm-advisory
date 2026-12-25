"""Report contexts shared by the print formats and the in-form previews.

``fa_spray_context`` mirrors ``reportHTML()`` in the Spray prototype field by
field; ``fa_basal_context`` mirrors the Basal prototype's printable layout.
Both are exposed to Jinja (see ``hooks.jinja``).
"""

import frappe
from frappe.utils import cint, flt, formatdate, getdate, today

from farm_advisory.utils import consultation_outputs as out
from farm_advisory.utils import i18n
from farm_advisory.utils.i18n import tr
from farm_advisory.utils.numbers import fmt, inr, inr0
from farm_advisory.utils.spray_calc import dose_key

BUNDLED_LOGO = "/assets/farm_advisory/images/agrismart_logo.png"
SPRAY_TEMPLATE = "farm_advisory/templates/print/spray_schedule.html"
BASAL_TEMPLATE = "farm_advisory/templates/print/basal_dose.html"


def farmer_category_text(value, lang):
	"""Farmer category in the record's language ("Small", "अल्प भूधारक", or both)."""
	from farm_advisory.utils.farmer import FARMER_CATEGORIES

	return i18n.opt(value, FARMER_CATEGORIES, lang) if value else ""


def dmy(value):
	"""``dmy()``: yyyy-mm-dd -> dd-mm-yyyy."""
	if not value:
		return ""
	d = getdate(value)
	return f"{d.day:02d}-{d.month:02d}-{d.year}"


def _settings():
	return frappe.get_cached_doc("Farm Advisory Settings")


def _recommended_by(doc):
	"""Who signs the print: the Recommended By user, else (older records) whoever created it."""
	if doc.get("recommended_by_name"):
		return doc.recommended_by_name
	user = doc.get("recommended_by") or doc.get("owner")
	return frappe.utils.get_fullname(user) if user else ""


def _mr(doctype, name, field):
	return frappe.db.get_value(doctype, name, field) if name else None


def _kv(label, value, cls=""):
	return {"label": label, "value": "" if value in (None, "") else str(value), "cls": cls}


# --------------------------------------------------------------------------- #
# Spray Schedule
# --------------------------------------------------------------------------- #
def fa_spray_context(doc):
	lang = doc.get_lang()

	def t(en, mr=None):
		return tr(en, mr, lang)

	s = _settings()
	branch = None
	branch_name = doc.branch or s.default_branch
	if branch_name and frappe.db.exists("Branch", branch_name):
		b = frappe.db.get_value(
			"Branch", branch_name, ["branch", "fa_branch_name_mr", "fa_address", "fa_phone"], as_dict=True
		)
		branch = {
			"label": t(b.branch, b.fa_branch_name_mr),
			"address": ", ".join(x.strip() for x in (b.fa_address or "").splitlines() if x.strip()),
			"phone": b.fa_phone or "",
		}

	recommended_by = _recommended_by(doc)
	farmer = [
		_kv(t("Farmer name", "शेतकऱ्याचे नाव"), doc.farmer_name, "w2"),
		_kv(t("Mobile", "मोबाईल"), doc.mobile_no),
		_kv(t("Address", "पत्ता"), doc.address_line(lang), "w2"),
		_kv(t("Recommended by", "शिफारस करणारे"), recommended_by),
		_kv(t("Farmer category", "शेतकरी वर्ग"), farmer_category_text(doc.farmer_category, lang)),
	]

	crop_label = t(doc.crop, _mr("Farm Crop", doc.crop, "crop_name_mr")) if doc.crop else ""
	variety_label = ""
	if doc.variety:
		v = (
			frappe.db.get_value(
				"Farm Crop Variety", doc.variety, ["variety_name", "variety_name_mr"], as_dict=True
			)
			or {}
		)
		variety_label = t(v.get("variety_name") or doc.variety, v.get("variety_name_mr"))
	equipment = ""
	if doc.spray_equipment:
		equipment = t(doc.spray_equipment, _mr("Spray Equipment", doc.spray_equipment, "equipment_name_mr"))
		if flt(doc.tank_capacity):
			equipment += f" – {fmt(doc.tank_capacity, 0)} L"
	water = flt(doc.total_water)
	cap = flt(doc.tank_capacity)
	plants = flt(doc.plant_count)
	crop = [
		_kv(t("Crop", "पीक"), crop_label),
		_kv(t("Variety", "वाण"), variety_label),
		_kv(t("Plantation date", "लागवड तारीख"), dmy(doc.plantation_date)),
		_kv(t("Crop age", "पिकाचे वय"), doc.crop_age, "w2"),
		_kv(
			t("Bahar / pruning", "बहार / छाटणी"),
			"" if doc.bahar in (None, "", "Not applicable") else i18n.opt(doc.bahar, i18n.BAHAR, lang),
		),
		_kv(t("Bahar date", "बहार तारीख"), dmy(doc.bahar_date)),
		_kv(t("Days since bahar", "बहारानंतर दिवस"), doc.bahar_age, "w2"),
		_kv(
			t("Area", "क्षेत्र"),
			f"{fmt(doc.area, 4)} {i18n.opt(doc.area_unit, i18n.AREA_UNITS, lang)}" if flt(doc.area) else "",
		),
		_kv(
			t("Spacing (row × plant)", "अंतर (ओळ × झाड)"),
			f"{fmt(doc.row_spacing, 4)} × {fmt(doc.plant_spacing, 4)} "
			+ f"{i18n.opt(doc.spacing_unit, i18n.SPACING_UNITS, lang)}"
			if flt(doc.row_spacing) and flt(doc.plant_spacing)
			else "",
		),
		_kv(t("No. of plants", "झाडांची संख्या"), fmt(plants, 0) if plants else ""),
		_kv(
			t("Total water", "एकूण पाणी"),
			f"{fmt(water, 1)} L ({fmt(doc.water_value, 4)} "
			+ f"{i18n.opt(doc.water_basis, i18n.WATER_BASIS, lang)})"
			if water
			else "",
			"w2",
		),
		_kv(t("Spray unit", "फवारणी यंत्र"), equipment),
		_kv(t("Tanks needed", "टाक्या"), str(cint(doc.tank_loads)) if water and cap else ""),
	]

	sprays = []
	products = doc.get("products") or []
	for sp in sorted(doc.get("sprays") or [], key=lambda x: x.spray_no or 0):
		rows = []
		for i, p in enumerate([p for p in products if p.spray_no == sp.spray_no], start=1):
			unit = dose_key(p.dose_unit)
			rows.append(
				{
					"no": i,
					"category": i18n.opt(p.category, i18n.SPRAY_CATEGORIES, lang),
					"product": t(p.product_name or p.product, p.product_name_mr),
					"dose": f"{fmt(p.dose, 2)} {unit}" if flt(p.dose) else "–",
					"total": f"{fmt(p.total_qty, 1)} {p.base_unit or ''}",
					"total_big": f"{fmt(p.total_qty_big, 3)} {p.big_unit or ''}",
					"tank": f"{fmt(p.per_tank_qty, 1)} {p.base_unit or ''}" if cap else "–",
					"packs": p.pack_suggestion or "–",
					"rate": fmt(p.rate, 2) if flt(p.rate) else "–",
					"amount": fmt(p.amount, 2),
				}
			)
		sprays.append(
			{
				"title": f"{t('Spray', 'फवारणी')} {sp.spray_no}",
				"date": dmy(sp.spray_date) or "__ / __ / ____",
				"rows": rows,
				"total": fmt(sp.spray_total, 2),
			}
		)

	L = {
		"title": t("SPRAY SCHEDULE", "फवारणी वेळापत्रक"),
		"phone": t("Phone", "फोन"),
		"farmer": t("Farmer details", "शेतकऱ्याची माहिती"),
		"crop": t("Crop & plot details", "पीक व प्लॉट माहिती"),
		"date": t("Date", "तारीख"),
		"category": t("Category", "प्रकार"),
		"product": t("Product", "उत्पादन"),
		"dose": t("Dose /L water", "मात्रा/लि. पाणी"),
		"total": t("Total qty", "एकूण प्रमाण"),
		"tank": t("Per tank", "प्रति टाकी"),
		"packs": t("Packs", "पॅक"),
		"rate": t("Rate ₹/L-kg", "दर ₹/लि-किलो"),
		"amount": t("Amount ₹", "रक्कम ₹"),
		"spray_total": t("Spray total", "फवारणी एकूण"),
		"summary": t("Spray cost summary", "फवारणी खर्च सारांश"),
		"spray": t("Spray", "फवारणी"),
		"products": t("Products", "उत्पादने"),
		"sprays_count": t("Sprays", "फवारण्या"),
		"water_per_spray": t("Water per spray", "प्रति फवारणी पाणी"),
		"tanks_per_spray": t("Tanks per spray", "प्रति फवारणी टाक्या"),
		"grand": t("GRAND TOTAL", "एकूण रक्कम"),
		"pack_value": t(
			"Value at full pack sizes (100 / 250 / 500 ml-gm, 1 / 5 L-kg)",
			"पूर्ण पॅकनुसार किंमत (100 / 250 / 500 मिली-ग्रॅ, 1 / 5 लि-किलो)",
		),
		"disclaimer": t(
			"Doses are as entered by the advisor. Always follow the label recommendation "
			"and safety precautions. Quantities are calculated as Dose × Water required.",
			"मात्रा सल्लागाराने भरल्यानुसार आहे. नेहमी लेबलवरील शिफारस व सुरक्षा सूचना पाळा. "
			"प्रमाण = मात्रा × लागणारे पाणी.",
		),
		"sign_farmer": t("Farmer signature", "शेतकरी सही"),
		"sign_recommended": t("Recommended by – signature", "शिफारस करणाऱ्याची सही"),
		"no": t("No.", "क्रमांक"),
		"generated": t("Generated on", "तयार केल्याची तारीख"),
	}
	return frappe._dict(
		lang=lang,
		L=L,
		date=dmy(doc.posting_date or today()),
		farmer_name=doc.farmer_name or "",
		recommended_by=recommended_by,
		logo=s.report_logo or BUNDLED_LOGO,
		company=s.company_name,
		email=s.report_email,
		tagline=s.report_tagline,
		branch=branch,
		farmer=farmer,
		crop=crop,
		sprays=sprays,
		kpi=frappe._dict(
			water=f"{fmt(water, 1)} L" if water else "–",
			tanks=str(cint(doc.tank_loads)) if water and cap else "–",
			products=len(products),
		),
		grand=inr(doc.grand_total),
		grand_pack=inr(doc.grand_pack_total),
		generated_on=dmy(today()),
		doc_name=doc.name if not doc.is_new() else "",
	)


# --------------------------------------------------------------------------- #
# Basal Dose
# --------------------------------------------------------------------------- #
def fa_basal_context(doc):
	s = _settings()
	crops = []
	ferts = doc.get("fertilizers") or []
	for c in sorted(doc.get("crops") or [], key=lambda x: x.crop_no or 0):
		variety = frappe.db.get_value("Farm Crop Variety", c.variety, "variety_name") if c.variety else ""
		rows = []
		for i, r in enumerate([r for r in ferts if r.crop_no == c.crop_no], start=1):
			rows.append(
				{
					"no": i,
					"fertilizer": r.fertilizer_name or r.fertilizer or "",
					"pack": fmt(r.pack_kg),
					"contains": r.contains or "",
					"rate": fmt(r.rate, 4),
					"unit": r.rate_unit or "",
					"kg": fmt(r.qty_kg),
					"basis": r.qty_basis or "",
					"bags": fmt(r.bags, 2),
					"cost": fmt(r.cost_per_bag, 2),
					"perkg": fmt(r.cost_per_kg),
					"amount": inr0(r.amount),
					"cpp": fmt(r.cost_per_plant),
				}
			)
		crops.append(
			{
				"title": c.crop + (f" – {variety}" if variety else ""),
				"crop": c.crop,
				"variety": variety or "—",
				"details": [
					("Row spacing", f"{fmt(c.row_spacing, 4)} {c.spacing_unit}"),
					("Plant spacing", f"{fmt(c.plant_spacing, 4)} {c.spacing_unit}"),
					("Area", f"{fmt(c.area)} {c.area_unit}"),
					("No. of plants", fmt(c.plant_count, 0) + (" (manual)" if c.plants_manual else "")),
				],
				"rows": rows,
				"t_gm": fmt(c.dose_gm_per_plant),
				"t_kg": fmt(c.total_qty_kg),
				"t_bags": fmt(c.total_bags, 2),
				"t_amount": inr0(c.total_cost),
				"t_cpp": "₹ " + fmt(c.cost_per_plant),
				"plants": fmt(c.plant_count, 0),
				"area": f"{fmt(c.area)} {c.area_unit}",
			}
		)
	purchase = [
		{"name": p.fertilizer_name, "pack": fmt(p.pack_kg), "kg": fmt(p.qty_kg), "amount": inr0(p.amount)}
		for p in doc.get("purchase_items") or []
	]
	recommended_by = _recommended_by(doc)
	return frappe._dict(
		company=s.company_name,
		company_email=s.report_email or "",
		branch=_branch_header(doc, s, lambda en, mr=None: en),
		date=formatdate(doc.posting_date or today(), "dd-mm-yyyy"),
		recommended_by=recommended_by,
		logo=s.report_logo or BUNDLED_LOGO,
		farmer_name=doc.farmer_name or "Farmer",
		address=doc.address_line("en"),
		mobile=doc.mobile_no or "",
		farmer_category=doc.farmer_category or "",
		whatsapp=doc.whatsapp_no or "",
		email=doc.email_id or "",
		printed_on=formatdate(today(), "dd-mm-yyyy"),
		rounding=doc.bag_rounding,
		crops=crops,
		purchase=purchase,
		# the prototype prints it from two lines; a multi-crop record always shows it
		show_purchase=len(purchase) > 1 or (len(crops) > 1 and bool(purchase)),
		crop_count=len(crops),
		total_plants=fmt(doc.total_plants, 0),
		total_kg=fmt(doc.total_qty_kg),
		grand=inr0(doc.grand_total),
		doc_name=doc.name if not doc.is_new() else "",
	)


# --------------------------------------------------------------------------- #
# Crop Consultation
# --------------------------------------------------------------------------- #
def _branch_header(doc, s, t):
	name = doc.branch or s.default_branch
	if not (name and frappe.db.exists("Branch", name)):
		return None
	b = frappe.db.get_value(
		"Branch", name, ["branch", "fa_branch_name_mr", "fa_address", "fa_phone"], as_dict=True
	)
	return {
		"label": t(b.branch, b.fa_branch_name_mr),
		"address": ", ".join(x.strip() for x in (b.fa_address or "").splitlines() if x.strip()),
		"phone": b.fa_phone or "",
	}


def fa_consultation_context(doc):
	from farm_advisory.utils import consultation_calc as cc

	lang = doc.get_lang()

	def t(en, mr=None):
		return tr(en, mr, lang)

	def opt(value, mapping):
		return t(value, mapping.get(value)) if value else ""

	s = _settings()
	has_gps = flt(doc.latitude) or flt(doc.longitude)
	farmer = [
		_kv(t("Name", "नाव"), doc.farmer_name, "w2"),
		_kv(t("Mobile", "मोबाईल"), doc.mobile_no),
		_kv(t("Farmer category", "शेतकरी वर्ग"), farmer_category_text(doc.farmer_category, lang)),
		_kv(t("Address", "पत्ता"), doc.address_line(lang), "w2"),
		_kv(t("Visit date", "भेट तारीख"), dmy(doc.visit_date)),
		_kv(t("GPS", "GPS"), f"{flt(doc.latitude):.6f}, {flt(doc.longitude):.6f}" if has_gps else ""),
		_kv(t("Consultant", "सल्लागार"), doc.consultant),
		_kv(t("Landmark", "खूण"), doc.landmark),
	]
	unit = i18n.opt(doc.farm_area_unit, i18n.AREA_UNITS, lang)

	def area(v):
		return f"{fmt(v, 4)} {unit}" if flt(v) else ""

	farm = [
		_kv(t("Total area", "एकूण क्षेत्र"), area(doc.total_area)),
		_kv(t("Irrigated", "सिंचित"), area(doc.irrigated_area)),
		_kv(t("Non-irrigated", "कोरडवाहू"), area(doc.non_irrigated_area)),
		_kv(t("Total plants", "एकूण झाडे"), fmt(doc.total_plants, 0) if cint(doc.total_plants) else ""),
	]
	blocks = []
	for b in doc.get("crop_blocks") or []:
		variety = ""
		if b.variety:
			v = (
				frappe.db.get_value(
					"Farm Crop Variety", b.variety, ["variety_name", "variety_name_mr"], as_dict=True
				)
				or {}
			)
			variety = t(v.get("variety_name") or b.variety, v.get("variety_name_mr"))
		spacing = ""
		if flt(b.row_spacing) and flt(b.plant_spacing):
			spacing = (
				f"{fmt(b.row_spacing, 4)} × {fmt(b.plant_spacing, 4)} "
				f"{i18n.opt(b.spacing_unit, i18n.SPACING_UNITS, lang)}"
			)
		blocks.append(
			{
				"no": b.block_no,
				"crop": t(b.crop, _mr("Farm Crop", b.crop, "crop_name_mr")) if b.crop else "",
				"variety": variety,
				"stage": opt(b.crop_stage, cc.STAGES),
				"age": b.plant_age or "",
				"area": f"{fmt(b.area, 4)} {i18n.opt(b.area_unit, i18n.AREA_UNITS, lang)}"
				if flt(b.area)
				else "",
				"spacing": spacing,
				"ppa": fmt(b.plants_per_acre, 0) if cint(b.plants_per_acre) else "",
				"plants": fmt(b.plant_count, 0) + (" *" if b.plants_manual else "")
				if cint(b.plant_count)
				else "",
			}
		)
	problems = [
		{
			"no": i,
			"type": opt(p.problem_type, cc.PROBLEMS),
			"part": opt(p.affected_part, cc.PARTS),
			"severity": opt(p.severity, cc.SEVERITY),
			"pct": f"{fmt(p.affected_pct)}%" if flt(p.affected_pct) else "",
			"block": str(p.block_no) if cint(p.block_no) else "",
			"observation": p.observation or "",
		}
		for i, p in enumerate(doc.get("problems") or [], start=1)
	]
	rx = [
		{
			"no": i,
			"product": p.product or "",
			"dose": f"{fmt(p.dose, 3)} {p.dose_unit or ''}" if flt(p.dose) else "",
			"per": p.per or "",
			"method": opt(p.method, cc.METHODS),
			"timing": p.timing or "",
			"remarks": p.remarks or "",
		}
		for i, p in enumerate(doc.get("prescription_items") or [], start=1)
	]
	irrigation = []
	if flt(doc.irr_water_l):
		irrigation = [
			_kv(t("Crop block", "पीक विभाग"), str(cint(doc.irr_block_no) or 1)),
			_kv(t("Drippers", "ड्रिपर"), fmt(doc.irr_dripper_count, 0)),
			_kv(t("Flow (L/h)", "प्रवाह (लि./तास)"), fmt(doc.irr_flow_lph, 1)),
			_kv(t("Water / irrigation (L)", "प्रति सिंचन पाणी (लि.)"), fmt(doc.irr_water_l, 1)),
			_kv(t("Per plant (L)", "प्रति झाड (लि.)"), fmt(doc.irr_water_per_plant, 2)),
			_kv(t("Depth over block (mm)", "विभागावर खोली (मिमी)"), fmt(doc.irr_depth_mm, 3)),
		]
	L = {
		"title": t("FARM PRESCRIPTION", "फार्म प्रिस्क्रिप्शन"),
		"phone": t("Phone", "फोन"),
		"farmer": t("Farmer & visit", "शेतकरी व भेट"),
		"farm": t("Farm", "शेत"),
		"blocks": t("Crop blocks", "पीक विभाग"),
		"crop": t("Crop", "पीक"),
		"variety": t("Variety", "वाण"),
		"stage": t("Stage", "अवस्था"),
		"age": t("Age", "वय"),
		"area": t("Area", "क्षेत्र"),
		"spacing": t("Spacing", "अंतर"),
		"plants": t("Plants", "झाडे"),
		"manual": t("* entered manually", "* स्वतः भरले"),
		"diagnosis": t("Diagnosis", "निदान"),
		"problem": t("Problem", "समस्या"),
		"part": t("Part", "भाग"),
		"severity": t("Severity", "तीव्रता"),
		"affected": t("Affected", "बाधित"),
		"block": t("Block", "विभाग"),
		"observation": t("Observation", "निरीक्षण"),
		"advisory": t("Advisory", "सल्ला"),
		"irrigation": t("Irrigation", "सिंचन"),
		"prescription": t("Prescription", "शिफारस"),
		"product": t("Product", "उत्पादन"),
		"dose": t("Dose", "मात्रा"),
		"per": t("Per", "प्रति"),
		"method": t("Method", "पद्धत"),
		"timing": t("Timing", "वेळ"),
		"remarks": t("Remarks", "सूचना"),
		"notes": t("Agronomic notes", "कृषी सूचना"),
		"followups": t("Follow-up plan", "पाठपुरावा"),
		"day": t("Day", "दिवस"),
		"next_visit": t("Next visit", "पुढील भेट"),
		"status": t("Status", "स्थिती"),
		"agronomist": t("Approving agronomist", "मान्यता देणारे तज्ज्ञ"),
		"reference": t("Reference", "संदर्भ"),
		"disclaimer": t(
			"Products and doses are decided by the agronomist; always follow the label and safety "
			"precautions. Satellite estimates are advisory and must be verified in the field.",
			"उत्पादने व मात्रा तज्ज्ञ ठरवतात; नेहमी लेबल व सुरक्षा सूचना पाळा. "
			"उपग्रह अंदाज सल्ला स्वरूपाचे असून प्रत्यक्ष पडताळणी आवश्यक.",
		),
		"draft": t("DRAFT – not yet approved by an agronomist", "मसुदा – तज्ज्ञ मान्यता बाकी"),
		"sign_farmer": t("Farmer signature", "शेतकरी सही"),
		"sign_agronomist": t("Agronomist signature", "तज्ज्ञ सही"),
		"generated": t("Generated on", "तयार केल्याची तारीख"),
		"ppa": t("Plants / acre", "झाडे / एकर"),
		"farm_id": t("Farm ID", "फार्म आयडी"),
		"tests": t("Soil & water test findings", "माती व पाणी चाचणी निष्कर्ष"),
		"parameter": t("Parameter", "घटक"),
		"value": t("Value", "मूल्य"),
		"result": t("Result", "निकाल"),
		"normal": t("Normal range", "सामान्य श्रेणी"),
		"test_meta": t("Lab / sample", "प्रयोगशाळा / नमुना"),
		"precautions": t("Spray precautions", "फवारणी खबरदारी"),
		"spray_plan": t("Spray schedules", "फवारणी वेळापत्रक"),
		"sprays": t("Sprays", "फवारण्या"),
		"next_spray": t("Next spray", "पुढील फवारणी"),
		"schedule": t("Schedule", "वेळापत्रक"),
		"date": t("Date", "तारीख"),
		"water": t("Water / acre (L)", "पाणी / एकर (लि.)"),
		"purpose": t("Purpose", "उद्देश"),
		"approved": t("Approved by", "मान्यता"),
		"issued": t("Issued by", "दिले"),
		"test_disclaimer": t(
			"Normal ranges are general ICAR reference limits. Crop-specific limits and the lab report "
			"take priority.",
			"सामान्य श्रेणी सर्वसाधारण ICAR संदर्भ आहेत. पिकानुसार मर्यादा व प्रयोगशाळा अहवाल प्राधान्याने मानावे.",
		),
	}
	return frappe._dict(
		lang=lang,
		L=L,
		logo=s.report_logo or BUNDLED_LOGO,
		company=s.company_name,
		email=s.report_email,
		branch=_branch_header(doc, s, t),
		farmer=farmer,
		farm=[x for x in farm if x["value"]],
		blocks=blocks,
		any_manual=any(b.plants_manual for b in doc.get("crop_blocks") or []),
		problems=problems,
		advisory=cc.advisory_cards(doc, lang),
		irrigation=irrigation,
		rx=rx,
		notes=doc.agronomic_notes or "",
		followups=[(d, dmy(dt)) for d, dt in cc.followup_dates(doc.visit_date)],
		next_visit=dmy(doc.next_visit),
		status=opt(doc.status, cc.STATUS),
		is_draft=doc.status in (None, "", "Draft"),
		agronomist=doc.agronomist or "",
		reference=doc.reference_id or "",
		generated_on=dmy(today()),
		doc_name=doc.name if not doc.is_new() else "",
		tests=out.test_findings(doc, lang),
		test_meta=" · ".join(x for x in (doc.test_lab, doc.test_sample_id, dmy(doc.test_sample_date)) if x),
		precautions=out.precautions(doc, lang),
		spray=out.linked_spray_rows(doc, lang),
		approved=_signoff(doc.approved_by, doc.approved_on),
		issued=_signoff(doc.issued_by, doc.issued_on),
	)


def _signoff(user, when):
	if not user:
		return ""
	name = frappe.db.get_value("User", user, "full_name") or user
	return f"{name} · {dmy(when)}" if when else name


def _sheet_base(doc, lang, t):
	s = _settings()
	return {
		"lang": lang,
		"logo": s.report_logo or BUNDLED_LOGO,
		"company": s.company_name,
		"email": s.report_email,
		"branch": _branch_header(doc, s, t),
		"farmer": doc.farmer_name or "",
		"village": ", ".join(x for x in (doc.village, doc.taluka) if x),
		"visit": dmy(doc.visit_date),
		"farm_id": doc.name if not doc.is_new() else "",
		"crop": ", ".join(
			dict.fromkeys(out._crop_label(b.crop, lang) for b in doc.get("crop_blocks") or [] if b.crop)
		),
		"consultant": doc.consultant or "",
		"is_draft": doc.status in (None, "", "Draft"),
		"generated_on": dmy(today()),
	}


def fa_consultation_sheet_context(doc, sheet="photos"):
	"""Context of the v5 photo sheet (photos ticked "Include in print")."""
	lang = doc.get_lang()

	def t(en, mr=None):
		return tr(en, mr, lang)

	r = _sheet_base(doc, lang, t)
	r["sheet"] = "photos"
	r["title"] = t("Photo record", "फोटो नोंद")
	r["photos"] = out.photo_sheet(doc, lang)
	r["L"] = {
		"phone": t("Phone", "फोन"),
		"farm_id": t("Farm ID", "फार्म आयडी"),
		"crop": t("Crop", "पीक"),
		"visit": t("Visit", "भेट"),
		"case": t("Case", "प्रकरण"),
		"none": t("No photos selected for print.", "प्रिंटसाठी फोटो निवडलेले नाहीत."),
		"footer": t(*out.FOOTER),
		"generated": t("Generated on", "तयार केल्याची तारीख"),
	}
	return frappe._dict(r)


def render_spray_html(doc):
	# The template is a fixed path in this app, not user input.
	# nosemgrep
	return frappe.render_template(SPRAY_TEMPLATE, {"r": fa_spray_context(doc)})


def render_basal_html(doc):
	# The template is a fixed path in this app, not user input.
	# nosemgrep
	return frappe.render_template(BASAL_TEMPLATE, {"r": fa_basal_context(doc)})
