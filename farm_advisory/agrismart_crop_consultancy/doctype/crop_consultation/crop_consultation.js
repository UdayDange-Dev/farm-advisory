// Copyright (c) 2026, Uday Dange and contributors
//
// Crop Consultation form — the Agrismart Crop Consultancy field app.
// Every figure, check and advisory card comes from
// farm_advisory.api.preview_crop_consultation (the same Python as validate());
// this script only collects input, captures GPS and shows the result.
// Nothing is kept in browser storage: the record is the Crop Consultation itself.

const CC_PF = "Crop Consultation Report";
const CC_PHOTO_PF = "Crop Consultation Photo Sheet";
const CC_PANELS = [
	"advisory_html",
	"data_checks",
	"followup_plan",
	"ndvi_chart",
	"obs_checklist",
	"test_summary",
	"rx_tests_html", // soil_test_html / water_test_html: built by cc_render_tests
];
const CC_PREVIEW = {
	method: "farm_advisory.api.preview_crop_consultation",
	tables: ["crop_blocks", "pumps", "problems"],
	after(frm, msg) {
		const panels = msg.panels || {};
		CC_PANELS.forEach((f) => {
			const field = frm.get_field(f);
			if (field) field.$wrapper.html(panels[f] || "");
		});
		cc_fill_test_results(frm, msg.tests || {});
		frm.__cc_cat_preview = frm.doc.farmer_category;
		cc_update_blocks(frm);
	},
};

// fields whose change alters a calculation, check or advisory card
const CC_RECALC_FIELDS = [
	"visit_date",
	"report_language",
	"first_name",
	"last_name",
	"mobile_no",
	"latitude",
	"longitude",
	"farm_area_unit",
	"total_area",
	"irrigated_area",
	"non_irrigated_area",
	"family_area",
	"dripper_lph",
	"water_ec",
	"water_bicarbonate",
	"soil_n",
	"soil_p",
	"soil_k",
	"soil_organic_carbon",
	"soil_ph",
	"pest_risk",
	"rain_probability",
	"wind_speed",
	"humidity",
	"temperature",
	"irr_block_no",
	"irr_drippers_per_plant",
	"irr_total_drippers",
	"irr_hours",
	"irr_required_per_plant",
	// v5 soil and water lab values
	"soil_t_ph",
	"soil_t_ec",
	"soil_t_oc",
	"soil_t_n",
	"soil_t_p",
	"soil_t_k",
	"soil_t_s",
	"soil_t_zn",
	"soil_t_fe",
	"soil_t_mn",
	"soil_t_cu",
	"soil_t_b",
	"soil_t_caco3",
	"water_ph",
	"water_tds",
	"water_sar",
	"water_rsc",
	"water_chloride",
	"water_boron",
	"water_hardness",
	"water_iron",
];

// Marathi labels from the prototype, used by the language switch
const CC_LABELS = {
	parent: {
		visit_tab: "भेट व शेतकरी",
		visit_date: "भेट तारीख",
		consultant: "ॲग्रीस्मार्ट सल्लागार",
		branch: "शाखा",
		status: "शिफारस स्थिती",
		next_visit: "पुढील भेट",
		farmer_section: "शेतकरी माहिती",
		customer: "ग्राहकाचे नाव",
		first_name: "पहिले नाव",
		middle_name: "वडिलांचे / मधले नाव",
		last_name: "आडनाव",
		farmer_name: "शेतकऱ्याचे नाव",
		village: "गाव",
		taluka: "तालुका",
		district: "जिल्हा",
		state: "राज्य",
		pin_code: "पिन कोड",
		landmark: "खूण",
		mobile_no: "मोबाईल नंबर",
		whatsapp_same_as_mobile: "मोबाईल नंबर प्रमाणेच",
		whatsapp_no: "व्हॉट्सअ‍ॅप नंबर",
		email_id: "ई-मेल आयडी",
		address_section: "पत्ता",
		customer_address: "ग्राहकाचा पत्ता",
		address_display: "पत्ता",
		gps_section: "GPS शेत ठिकाण",
		latitude: "अक्षांश",
		longitude: "रेखांश",
		gps_accuracy: "अचूकता (मी)",
		farm_tab: "शेत व पिके",
		farm_area_section: "शेत क्षेत्र",
		farm_area_unit: "क्षेत्र एकक",
		total_area: "एकूण क्षेत्र",
		irrigated_area: "सिंचित",
		non_irrigated_area: "कोरडवाहू",
		area_7_12: "७/१२ नुसार क्षेत्र",
		area_8a: "८अ नुसार क्षेत्र",
		family_area: "कुटुंबाचे एकूण क्षेत्र",
		crop_area_total: "पीक विभाग क्षेत्र",
		landholder_area_total: "जमीनधारक क्षेत्र",
		total_plants: "एकूण झाडे",
		crop_blocks_section: "पीक व प्लॉट माहिती",
		crop_blocks: "पीक विभाग",
		landholders_section: "कुटुंबातील जमीनधारक / सहमालक",
		documents_section: "नकाशे व जमीन कागदपत्रे",
		water_tab: "पाणी व साधने",
		water_sources_section: "सिंचन स्रोत",
		pumps_section: "विद्युत पंप",
		drip_section: "ठिबक / सिंचन व्यवस्था",
		drip_area: "ठिबकखालील क्षेत्र (एकर)",
		dripper_lph: "ड्रिपर विसर्ग (LPH)",
		water_quality_section: "पाण्याची गुणवत्ता",
		infrastructure_section: "पायाभूत सुविधा व यंत्रे",
		diagnosis_tab: "निदान",
		problems_section: "निदान प्रकरणे",
		history_section: "अलीकडील इतिहास",
		last_pesticide: "शेवटचे कीटकनाशक / बुरशीनाशक",
		last_fertilizer: "शेवटचे खत / सूक्ष्म अन्नद्रव्य",
		last_irrigation: "शेवटचे सिंचन",
		recent_rainfall: "अलीकडील पाऊस",
		previous_pest_disease: "आधीची कीड / रोग",
		photos_section: "फोटो",
		satellite_tab: "उपग्रह (Satyukt)",
		ndvi_section: "पीक आरोग्य (NDVI) कल",
		ndvi_status: "पीक आरोग्य",
		soil_section: "मृदा माहिती",
		soil_n: "नत्र (N)",
		soil_p: "स्फुरद (P)",
		soil_k: "पालाश (K)",
		soil_organic_carbon: "सेंद्रिय कर्ब",
		soil_ph: "मातीचा pH",
		soil_moisture: "मातीतील ओलावा",
		pest_risk: "कीड / रोग धोका",
		weather_section: "हवामान (पुढील २४–४८ तास)",
		rain_probability: "पावसाची शक्यता %",
		wind_speed: "वारा (किमी/तास)",
		humidity: "आर्द्रता %",
		temperature: "तापमान °C",
		spray_decision: "फवारणी निर्णय",
		advisory_tab: "सल्ला व शिफारस",
		advisory_section: "सल्ला इंजिन",
		irrigation_section: "सिंचन कॅल्क्युलेटर",
		irr_block_no: "पीक विभाग क्र.",
		irr_drippers_per_plant: "प्रति झाड ड्रिपर",
		irr_total_drippers: "किंवा एकूण ड्रिपर",
		irr_hours: "तास प्रति सिंचन",
		irr_required_per_plant: "आवश्यक लि. / झाड / सिंचन (ऐच्छिक)",
		irr_flow_lph: "प्रवाह (लि./तास)",
		irr_water_l: "प्रति सिंचन पाणी (लि.)",
		irr_water_per_plant: "प्रति झाड (लि.)",
		irr_depth_mm: "विभागावर खोली (मिमी)",
		prescription_section: "शिफारस (तज्ज्ञ)",
		agronomist: "मान्यता देणारे तज्ज्ञ",
		prescription_items: "उत्पादने / खते",
		agronomic_notes: "कृषी सूचना, सिंचन व बिगर-रासायनिक उपाय",
		followup_section: "पाठपुरावा नोंद",
		followups: "पाठपुरावा",
	},
	crop_blocks: {
		block_no: "विभाग क्र.",
		crop: "पीक",
		variety: "वाण",
		crop_stage: "पीक अवस्था",
		bahar: "बहार",
		area: "क्षेत्र",
		plant_count: "झाडांची संख्या",
		plantation_date: "लागवडीची तारीख",
	},
	problems: {
		block_no: "पीक विभाग क्र.",
		problem_type: "समस्येचा प्रकार",
		affected_part: "बाधित भाग",
		severity: "तीव्रता",
		affected_pct: "बाधित क्षेत्र %",
		observation: "लक्षणे / निरीक्षण",
	},
	prescription_items: {
		category: "प्रकार",
		product: "उत्पादन / घटक",
		dose: "मात्रा",
		dose_unit: "एकक",
		per: "प्रति",
		method: "पद्धत",
	},
};
const CC_TABLES = {
	crop_blocks: "Crop Consultation Block",
	problems: "Crop Consultation Problem",
	prescription_items: "Crop Consultation Prescription",
};

const CC_CSS = `
.fa-cc{font-size:13px}
.fa-cc-chip{display:inline-block;border:1px solid var(--border-color);border-radius:12px;padding:2px 10px;margin:2px 4px 2px 0;background:var(--subtle-fg)}
.fa-cc-note{border-radius:8px;padding:6px 10px;margin:6px 0;background:var(--green-50,#eef8f1);color:var(--text-color)}
.fa-cc-note.warn{background:var(--yellow-50,#fff8e1)}
.fa-cc-note.bad{background:var(--red-50,#fdecea)}
.fa-cc-card{border:1px solid var(--border-color);border-left:4px solid var(--green-500,#2f8b68);border-radius:8px;padding:8px 12px;margin:8px 0}
.fa-cc-card.warn{border-left-color:var(--yellow-500,#d4a017)}
.fa-cc-card.bad{border-left-color:var(--red-500,#c0392b)}
.fa-cc-card h4{font-size:14px;margin:0 0 6px}
.fa-cc-card ul{margin:0;padding-left:18px}
.fa-cc-chip.ok{background:#dcf5e4;color:#166534;border-color:#bfe8cc}
.fa-cc-chip.warn{background:#fff0d6;color:#8a5200;border-color:#f3d9a8}
.fa-cc-chip.bad{background:#ffe1e1;color:#b91c1c;border-color:#f5bcbc}
.fa-cc-sub{color:var(--text-muted);font-size:11px;margin:6px 0 2px}
.fa-cc-tests{width:100%;border-collapse:collapse}
.fa-cc-tests td,.fa-cc-tests th{border-bottom:1px solid var(--border-color);padding:6px;vertical-align:top;text-align:left}
.fa-cc-w5{display:grid;grid-template-columns:auto 1fr;gap:2px 10px;margin-bottom:6px;font-size:12px}
@media (max-width:640px){.fa-cc-w5{grid-template-columns:1fr}.fa-cc-card{padding:6px 8px}}
`;

// ── prescription workflow (server rules in utils/consultation_workflow.py) ──────────────
const CC_APPROVER_ROLES = ["Farm Agronomist", "Farm Advisory Manager", "System Manager"];
const CC_LOCKED = ["Agronomist Approved", "Issued to Farmer"];
// still editable once approved
const CC_OPEN_FIELDS = ["followups", "next_visit"];

function cc_is_approver() {
	return (
		frappe.session.user === "Administrator" ||
		CC_APPROVER_ROLES.some((r) => frappe.user.has_role(r))
	);
}

async function cc_action(frm, method, args, freeze_message) {
	await farm_advisory.ensure_saved(frm);
	await frm.call({ method, doc: frm.doc, args, freeze: true, freeze_message });
	await frm.reload_doc();
}

async function cc_approve(frm) {
	await farm_advisory.ensure_saved(frm);
	const r = await frm.call({ method: "get_approval_gaps", doc: frm.doc });
	const gaps = r.message || [];
	if (gaps.length) {
		frappe.msgprint({
			title: __("Not Ready for Approval"),
			indicator: "orange",
			message:
				__("Complete these before approval:") +
				"<ul>" +
				gaps.map((g) => `<li>${frappe.utils.escape_html(g)}</li>`).join("") +
				"</ul>",
		});
		return;
	}
	frappe.confirm(
		__(
			"Approve this prescription as {0}? It is then locked; only follow-ups, the next visit and spray status can change.",
			[frappe.session.user_fullname]
		),
		() => cc_action(frm, "approve_prescription", {}, __("Approving…"))
	);
}

function cc_revert(frm) {
	frappe.prompt(
		{
			fieldname: "reason",
			fieldtype: "Small Text",
			label: __("Reason for reverting to Draft"),
			reqd: 1,
		},
		(v) => cc_action(frm, "revert_to_draft", { reason: v.reason }, __("Reverting…")),
		__("Revert to Draft"),
		__("Revert")
	);
}

async function cc_make_spray_schedule(frm) {
	if (!(await farm_advisory.ensure_saved(frm))) return;
	const blocks = (frm.doc.crop_blocks || []).filter((b) => b.crop);
	const open = (block_no) =>
		frappe.model.open_mapped_doc({
			method: "farm_advisory.agrismart_crop_consultancy.doctype.crop_consultation.crop_consultation.make_spray_schedule",
			frm,
			args: { block_no },
		});
	if (blocks.length <= 1) return open(blocks.length ? blocks[0].block_no : 1);
	frappe.prompt(
		{
			fieldname: "block_no",
			fieldtype: "Select",
			label: __("Crop Block"),
			reqd: 1,
			options: blocks.map((b) => ({
				value: String(b.block_no),
				label: `${b.block_no}. ${b.crop}${b.variety ? " · " + b.variety : ""}`,
			})),
			default: String(blocks[0].block_no),
		},
		(v) => open(cint(v.block_no)),
		__("Schedule Spray"),
		__("Open Spray Schedule")
	);
}

/** Show the lock on screen (the server enforces it whatever the form does). */
function cc_apply_lock(frm) {
	const locked = CC_LOCKED.includes(frm.doc.status);
	frm.__cc_ro = frm.__cc_ro || {};
	frm.meta.fields.forEach((df) => {
		if (
			["Section Break", "Column Break", "Tab Break", "HTML", "Button"].includes(df.fieldtype)
		)
			return;
		if (CC_OPEN_FIELDS.includes(df.fieldname)) return;
		const f = frm.fields_dict[df.fieldname];
		if (!f) return;
		if (!(df.fieldname in frm.__cc_ro)) frm.__cc_ro[df.fieldname] = f.df.read_only || 0;
		frm.set_df_property(df.fieldname, "read_only", locked ? 1 : frm.__cc_ro[df.fieldname]);
	});
	if (locked) {
		const by = frm.doc.agronomist || frm.doc.approved_by || "";
		frm.set_intro(
			__(
				"{0} by {1} on {2}. Locked: only follow-ups, the next visit and the spray status can change.",
				[
					__(frm.doc.status),
					frappe.utils.escape_html(by),
					frappe.datetime.str_to_user(
						frm.doc.status === "Issued to Farmer"
							? frm.doc.issued_on
							: frm.doc.approved_on
					),
				]
			),
			"green"
		);
	} else if (!frm.is_new()) {
		frm.set_intro(__("Draft prescription: not yet approved by an agronomist."), "orange");
	}
}

/** Copy the prescription text (sent through Frappe WhatsApp); a Draft asks first, as in v5. */
function cc_copy_text(frm) {
	const copy = () => farm_advisory.copy_text(frm);
	if (frm.doc.status === "Draft") {
		frappe.confirm(
			__("This prescription is still a DRAFT, not agronomist-approved. Copy it anyway?"),
			copy
		);
		return;
	}
	copy();
}

function cc_print_photos(frm) {
	const ok = (frm.doc.photos || []).some(
		(p) => (p.media_type || "Photo") === "Photo" && p.image && p.include_in_print
	);
	if (!ok) {
		frappe.msgprint(
			__('No photos selected for print. Tick "Include in print" on a photo row.')
		);
		return;
	}
	farm_advisory.print(frm, CC_PHOTO_PF);
}

function cc_recalc(frm) {
	farm_advisory.preview(frm, CC_PREVIEW);
}

function cc_style() {
	if (document.getElementById("fa-cc-style")) return;
	const s = document.createElement("style");
	s.id = "fa-cc-style";
	s.textContent = CC_CSS;
	document.head.appendChild(s);
}

function cc_gps_map(frm) {
	const f = frm.get_field("gps_map");
	if (!f) return;
	const { latitude: lat, longitude: lon } = frm.doc;
	if (!lat && !lon) return f.$wrapper.html("");
	const q = `${lat},${lon}`;
	f.$wrapper.html(
		`<a class="btn btn-xs btn-default" target="_blank" rel="noopener noreferrer"
			href="https://www.google.com/maps?q=${encodeURIComponent(q)}">${__("Open in Maps")}</a>`
	);
}

function cc_capture_gps(frm) {
	if (!navigator.geolocation) {
		frappe.msgprint(__("This device or browser cannot read the location."));
		return;
	}
	frappe.show_alert({ message: __("Reading GPS location…"), indicator: "blue" });
	navigator.geolocation.getCurrentPosition(
		async (pos) => {
			const c = pos.coords;
			await frm.set_value({
				latitude: Number(c.latitude.toFixed(6)),
				longitude: Number(c.longitude.toFixed(6)),
				gps_accuracy: Math.round(c.accuracy * 10) / 10,
				gps_captured_on: frappe.datetime.now_datetime(),
			});
			frappe.show_alert({
				message: __("GPS captured (±{0} m)", [Math.round(c.accuracy)]),
				indicator: "green",
			});
		},
		(err) => frappe.msgprint(__("Could not read the location: {0}", [err.message])),
		{ enableHighAccuracy: true, timeout: 20000, maximumAge: 0 }
	);
}

function cc_import_satyukt(frm) {
	const d = new frappe.ui.Dialog({
		title: __("Import Satyukt JSON"),
		fields: [
			{
				fieldname: "json",
				fieldtype: "Code",
				options: "JSON",
				reqd: 1,
				label: __("Paste Satyukt JSON"),
				description: __(
					'Example: {"ndvi":[{"date":"2026-08-01","v":0.62}],"soil":{"n":"Low","p":"Medium","k":"High","soc":"Low","ph":7.8},"moisture":"Medium","pest":"Moderate","weather":{"rain":20,"wind":8,"hum":70,"temp":31}}'
				),
			},
		],
		primary_action_label: __("Import"),
		async primary_action(v) {
			const r = await frappe.call({
				method: "farm_advisory.api.parse_satyukt_json",
				args: { content: v.json },
			});
			const { values = {}, ndvi = [] } = r.message || {};
			const apply = async () => {
				await frm.set_value(values);
				if (ndvi.length) {
					frm.clear_table("ndvi_readings");
					ndvi.forEach((row) => frm.add_child("ndvi_readings", row));
					frm.refresh_field("ndvi_readings");
				}
				d.hide();
				frappe.show_alert({
					message: __("Satyukt data imported – review before saving"),
					indicator: "green",
				});
				cc_recalc(frm);
			};
			if (ndvi.length && (frm.doc.ndvi_readings || []).length) {
				frappe.confirm(
					__("Replace the {0} NDVI reading(s) already on this visit?", [
						frm.doc.ndvi_readings.length,
					]),
					apply
				);
			} else {
				apply();
			}
		},
	});
	d.show();
}

const cc_handlers = {
	setup(frm) {
		frm.set_query("variety", "crop_blocks", (doc, cdt, cdn) => ({
			filters: { crop: locals[cdt][cdn].crop || "" },
		}));
		frm.set_query("item", "prescription_items", () => ({ filters: { disabled: 0 } }));
		farm_advisory.setup_address_query(frm);
	},

	onload(frm) {
		cc_style();
		if (!frm.is_new()) return;
		frappe.db.get_doc("Farm Advisory Settings").then((s) => {
			if (!frm.doc.branch && s.default_branch) frm.set_value("branch", s.default_branch);
			if (
				s.default_report_language &&
				frm.doc.report_language !== s.default_report_language
			) {
				frm.set_value("report_language", s.default_report_language);
			}
		});
		if (!(frm.doc.crop_blocks || []).length) {
			frm.add_child("crop_blocks", { block_no: 1 });
			frm.refresh_field("crop_blocks");
		}
	},

	refresh(frm) {
		cc_style();
		cc_snapshot_cases(frm);
		frm.trigger("apply_language");
		cc_gps_map(frm);
		cc_recalc(frm);

		frm.add_custom_button(__("Capture GPS"), () => cc_capture_gps(frm));
		if (frm.is_new() && frappe.user.has_role("System Manager"))
			frm.add_custom_button(__("Load Demo Data"), () => cc_load_demo(frm));
		if (!frm.doc.customer) {
			frm.add_custom_button(__("Create Customer"), () => farm_advisory.create_customer(frm));
		}
		if (!frm.is_new()) {
			frm.add_custom_button(__("Add Follow-up"), () => {
				frm.add_child("followups", { followup_date: frappe.datetime.get_today() });
				frm.refresh_field("followups");
				frm.scroll_to_field("followups");
			});
		}
		frm.add_custom_button(__("Print"), () => farm_advisory.print(frm, CC_PF), __("Report"));
		frm.add_custom_button(
			__("Download PDF"),
			() => farm_advisory.download_pdf(frm, CC_PF),
			__("Report")
		);
		frm.add_custom_button(__("Copy Text"), () => cc_copy_text(frm), __("Report"));
		frm.add_custom_button(__("Print Photo Sheet"), () => cc_print_photos(frm), __("Report"));

		cc_apply_lock(frm);
		cc_render_blocks(frm);
		cc_render_tests(frm);
		const D = __("Diagnosis");
		if (!CC_LOCKED.includes(frm.doc.status)) {
			frm.add_custom_button(__("Photos & Video (camera)"), () => cc_open_camera(frm), D);
		}
		frm.add_custom_button(__("Speak Symptoms"), () => cc_speak(frm), D);
		if (!frm.is_new()) {
			const P = __("Prescription");
			if (cc_is_approver()) {
				if (frm.doc.status === "Draft")
					frm.add_custom_button(__("Approve"), () => cc_approve(frm), P);
				if (frm.doc.status === "Agronomist Approved")
					frm.add_custom_button(
						__("Issue to Farmer"),
						() => cc_action(frm, "issue_prescription", {}, __("Issuing…")),
						P
					);
				if (CC_LOCKED.includes(frm.doc.status))
					frm.add_custom_button(__("Revert to Draft"), () => cc_revert(frm), P);
			}
			if (frappe.model.can_create("Spray Schedule")) {
				frm.add_custom_button(__("Schedule Spray"), () => cc_make_spray_schedule(frm));
			}
		}
		cc_render_spray_schedules(frm);
	},

	apply_language(frm) {
		farm_advisory.apply_labels(
			frm,
			CC_LABELS,
			farm_advisory.lang_key(frm.doc.report_language),
			CC_TABLES
		);
	},

	report_language(frm) {
		frm.trigger("apply_language");
		cc_render_tests(frm);
		cc_render_blocks(frm);
		cc_recalc(frm);
	},

	satellite_import(frm) {
		cc_import_satyukt(frm);
	},

	// ── farmer ─────────────────────────────────────────────────────────
	customer(frm) {
		farm_advisory.fill_from_customer(frm);
	},
	customer_address(frm) {
		farm_advisory.fill_address(frm);
	},
	mobile_no(frm) {
		farm_advisory.sync_whatsapp(frm);
		cc_recalc(frm);
	},
	whatsapp_same_as_mobile(frm) {
		farm_advisory.sync_whatsapp(frm);
	},
	latitude(frm) {
		cc_gps_map(frm);
		cc_recalc(frm);
	},
	longitude(frm) {
		cc_gps_map(frm);
		cc_recalc(frm);
	},

	// ── tables ─────────────────────────────────────────────────────────
	farmer_category(frm) {
		// only a person choosing fires this before the preview: keep their choice
		if (
			!frm.__fa_filling &&
			!frm.doc.farmer_category_manual &&
			frm.__cc_cat_preview !== frm.doc.farmer_category
		) {
			frm.set_value("farmer_category_manual", 1);
		}
	},
	farmer_category_manual: cc_recalc,
};
CC_RECALC_FIELDS.forEach((f) => {
	if (!cc_handlers[f]) cc_handlers[f] = cc_recalc;
});
frappe.ui.form.on("Crop Consultation", cc_handlers);

// Table add / remove / move events are raised on the child DocType, not on the parent form.
const cc_case_moved = (frm) => {
	cc_remap_cases(frm);
	cc_recalc(frm);
};
frappe.ui.form.on("Crop Consultation Problem", {
	problems_add: cc_snapshot_cases,
	problems_remove: cc_case_moved,
	problems_move: cc_case_moved,
});
frappe.ui.form.on("Crop Consultation Block", { crop_blocks_remove: cc_recalc });
frappe.ui.form.on("Crop Consultation Landholder", { landholders_remove: cc_recalc });
frappe.ui.form.on("Crop Consultation Photo", { photos_add: cc_recalc, photos_remove: cc_recalc });
frappe.ui.form.on("Crop Consultation NDVI", { ndvi_readings_remove: cc_recalc });
frappe.ui.form.on("Crop Consultation Pump", { pumps_remove: cc_recalc });

frappe.ui.form.on("Crop Consultation Block", {
	crop(frm, cdt, cdn) {
		const row = locals[cdt][cdn];
		if (row.variety) frappe.model.set_value(cdt, cdn, "variety", "");
		if (!row.crop) return cc_recalc(frm);
		frappe.db
			.get_value("Farm Crop", row.crop, ["default_row_spacing", "default_plant_spacing"])
			.then((r) => {
				const c = r.message || {};
				// fill the crop's usual spacing only into empty fields; typed values are kept
				if (!row.row_spacing && c.default_row_spacing)
					row.row_spacing = c.default_row_spacing;
				if (!row.plant_spacing && c.default_plant_spacing)
					row.plant_spacing = c.default_plant_spacing;
				frm.refresh_field("crop_blocks");
				cc_recalc(frm);
			});
	},
	plant_count(frm, cdt, cdn) {
		// only a person typing fires this — the preview writes the field silently
		const row = locals[cdt][cdn];
		if (!row.plants_manual) frappe.model.set_value(cdt, cdn, "plants_manual", 1);
		cc_recalc(frm);
	},
	variety: cc_recalc,
	crop_stage: cc_recalc,
	plantation_date: cc_recalc,
	area: cc_recalc,
	area_unit: cc_recalc,
	row_spacing: cc_recalc,
	plant_spacing: cc_recalc,
	spacing_unit: cc_recalc,
	plants_manual: cc_recalc,
	age_mode: cc_recalc,
	age_value: cc_recalc,
	age_unit: cc_recalc,
});

frappe.ui.form.on("Crop Consultation Pump", { discharge: cc_recalc, discharge_unit: cc_recalc });
frappe.ui.form.on("Crop Consultation Photo", { case_no: cc_recalc, media_type: cc_recalc });

frappe.ui.form.on("Crop Consultation Landholder", { area: cc_recalc });

frappe.ui.form.on("Crop Consultation Problem", {
	block_no: cc_recalc,
	problem_type: cc_recalc,
	affected_part: cc_recalc,
	severity: cc_recalc,
	affected_pct: cc_recalc,
	observation: cc_recalc,
});

frappe.ui.form.on("Crop Consultation NDVI", { reading_date: cc_recalc, ndvi: cc_recalc });

frappe.ui.form.on("Crop Consultation Prescription", {
	item(frm, cdt, cdn) {
		const row = locals[cdt][cdn];
		if (!row.item || row.product) return;
		frappe.db.get_value("Item", row.item, "item_name").then((r) => {
			frappe.model.set_value(cdt, cdn, "product", (r.message || {}).item_name || row.item);
		});
	},
});

// ════════════════════════════════════════════════════════════════════════════════════
// v5 screens: soil & water test table, camera (photo + video), voice input, Marathi labels
// ════════════════════════════════════════════════════════════════════════════════════

// ── Marathi labels for the v5 fields (later keys override the older ones) ────────────
Object.assign(CC_LABELS.parent, {
	tests_tab: "माती व पाणी चाचणी",
	diagnosis_tab: "निदान व फोटो",
	advisory_tab: "शिफारस",
	spray_tab: "फवारणी वेळापत्रक",
	satellite_tab: "उपग्रह व साधने",
	crop_block_count: "पीक विभाग",
	filter_sand: "सँड फिल्टर",
	filter_screen: "स्क्रीन फिल्टर",
	filter_disc: "डिस्क फिल्टर",
	filter_hydrocyclone: "हायड्रोसायक्लोन",
	filtration: "इतर फिल्टर टिप्पणी",
	test_meta_section: "चाचणी अहवाल तपशील",
	test_lab: "प्रयोगशाळा",
	test_sample_id: "नमुना क्र.",
	test_sample_date: "नमुना तारीख",
	soil_depth_cm: "मातीची खोली (सेमी)",
	water_quality_section: "सिंचन पाणी चाचणी (प्रयोगशाळा)",
	water_sodium: "सोडियम (mg/L)",
	test_summary_section: "अर्थ",
	tests_normal: "सामान्य",
	tests_watch: "निरीक्षण",
	tests_action: "उपाय आवश्यक",
	checklist_section: "निरीक्षण यादी",
	photos_section: "फोटो व व्हिडिओ",
	photos: "फोटो व व्हिडिओ",
	approval_section: "शिफारस स्थिती व मान्यता",
	approved_by: "मान्यता देणारे",
	approved_on: "मान्यता दिनांक",
	issued_by: "दिले (वापरकर्ता)",
	issued_on: "शेतकऱ्यास दिल्याचा दिनांक",
	reference_id: "संदर्भ क्र.",
	rx_tests_section: "माती व पाणी चाचणी निष्कर्ष",
	precautions_section: "फवारणी खबरदारी",
	prec_ph: "मिश्रणापूर्वी फवारणीच्या पाण्याचा pH सुमारे ६.० करा.",
	prec_seq: "योग्य मिश्रण क्रम पाळा (लेबलनुसार; उदा. WALES).",
	prec_water: "स्वच्छ पाणी वापरा (गढूळ पाणी नको).",
	prec_qty: "फक्त आवश्यक तेवढेच मिश्रण करा व त्याच दिवशी फवारा.",
	prec_ppe: "संरक्षक कपडे, हातमोजे व मास्क वापरा.",
	prec_phi: "लेबलनुसार काढणीपूर्व कालावधी पाळा.",
	prec_wind: "जोराचा वारा, पाऊस किंवा कडक उन्हात फवारू नका.",
	prescription_section: "उत्पादने / खते",
	spray_schedule_section: "फवारणी वेळापत्रक",
	soil_ph: "मातीचा pH (उपग्रह अंदाज)",
});
Object.assign(CC_LABELS.crop_blocks, {
	age_mode: "वय पद्धत",
	age_value: "झाडाचे वय",
	age_unit: "वयाचे एकक",
	plants_per_acre: "प्रति एकर झाडे",
	row_spacing: "ओळी ते ओळी अंतर",
	plant_spacing: "झाड ते झाड अंतर",
	spacing_unit: "अंतराचे एकक",
	irrigation_method: "सिंचन पद्धत",
	plant_age: "झाडाचे वय",
});
Object.assign(CC_LABELS.problems, {
	crop_stage: "पिकाची अवस्था",
	since_days: "किती दिवसांपासून",
	observed_on: "निरीक्षण तारीख",
	evidence_count: "पुरावा (फोटो / व्हिडिओ)",
	diagnosis_note: "निदान / तज्ज्ञ निष्कर्ष",
});
Object.assign(CC_LABELS.parent, {
	land_r: "एकूण क्षेत्र (आर)",
	farmer_category: "शेतकरी वर्ग",
	farmer_category_manual: "शेतकरी वर्ग स्वतः निवडला",
});
Object.assign(CC_LABELS.prescription_items, { timing: "वेळ", remarks: "शेरा" });
Object.assign(CC_LABELS, {
	photos: {
		media_type: "प्रकार",
		image: "फोटो",
		video: "व्हिडिओ",
		plant_part: "टॅग",
		case_no: "निदान प्रकरण क्र.",
		caption: "टिप",
		include_in_print: "प्रिंट",
		captured_on: "वेळ",
	},
	pumps: {
		pump_hp: "पंप HP",
		source_ref: "स्रोत / विहीर क्र.",
		discharge: "विसर्ग",
		discharge_unit: "विसर्ग एकक",
		head_m: "हेड (मी.)",
		status: "स्थिती",
	},
	followups: {
		followup_date: "तारीख",
		action_done: "शेतकऱ्याने उपाय केला?",
		result: "परिणाम",
		note: "टिप्पणी",
	},
	landholders: {
		holder_name: "नाव",
		relation: "नाते",
		survey_no: "सर्व्हे / गट नं.",
		area: "क्षेत्र",
		mobile_no: "मोबाईल",
	},
	water_sources: { source: "पाण्याचा स्रोत" },
	infrastructure: {
		item_type: "वस्तू",
		brand: "ब्रँड",
		qty: "संख्या",
		item_condition: "स्थिती",
		year: "वर्ष",
		remarks: "शेरा",
	},
});
Object.assign(CC_TABLES, {
	photos: "Crop Consultation Photo",
	pumps: "Crop Consultation Pump",
	followups: "Crop Consultation Follow Up",
	landholders: "Crop Consultation Landholder",
	water_sources: "Crop Consultation Water Source",
	infrastructure: "Crop Consultation Infrastructure",
});

function cc_t(frm, en, mr) {
	const l = farm_advisory.lang_key(frm.doc.report_language);
	return l === "en" ? en : l === "mr" ? mr : `${en} / ${mr}`;
}
const cc_e = (x) => frappe.utils.escape_html(x == null ? "" : String(x));

// ── Soil & water test table (v5): inputs built once, result chips from the preview ────
const CC_REF = {};
async function cc_test_reference(lang) {
	if (!CC_REF[lang]) {
		CC_REF[lang] =
			(await frappe.call({ method: "farm_advisory.api.get_test_reference", args: { lang } }))
				.message || [];
	}
	return CC_REF[lang];
}

async function cc_render_tests(frm) {
	const lang = farm_advisory.lang_key(frm.doc.report_language);
	const ref = await cc_test_reference(lang);
	const locked = CC_LOCKED.includes(frm.doc.status);
	frm.toggle_display(
		ref.map((r) => r.field),
		false
	); // the table below is the input
	const key = [frm.doc.name, lang, locked].join("|");
	["soil", "water"].forEach((group) => {
		const field = frm.get_field(`${group}_test_html`);
		if (!field) return;
		const $w = field.$wrapper;
		if ($w.attr("data-cc-key") === key && $w.find("table").length) {
			// same layout: only bring values in that changed elsewhere (never the one being typed)
			$w.find("input[data-cc-test]").each((_, el) => {
				if (document.activeElement === el) return;
				const v = frm.doc[el.dataset.ccTest];
				el.value = v ? v : "";
			});
			return;
		}
		const rows = ref
			.filter((r) => r.group === group)
			.map((r) => {
				const v = frm.doc[r.field];
				return `<tr>
				<td><b>${cc_e(r.label)}</b>${r.unit ? `<div class="fa-cc-sub">${cc_e(r.unit)}</div>` : ""}</td>
				<td style="width:130px"><input type="number" step="any" inputmode="decimal" class="form-control input-sm"
					data-cc-test="${r.field}" value="${v ? cc_e(v) : ""}" ${locked ? "disabled" : ""}></td>
				<td><span data-cc-res="${r.field}"><span class="fa-cc-chip">—</span></span>
					<div class="fa-cc-sub">${cc_e(cc_t(frm, "Normal range", "सामान्य श्रेणी"))}: ${cc_e(r.normal)}${
					r.unit ? " (" + cc_e(r.unit) + ")" : ""
				}
					<br><i>${cc_e(cc_t(frm, "Reference", "संदर्भ"))}: ${cc_e(r.source)}</i></div></td></tr>`;
			});
		const title =
			group === "soil"
				? `<h5 style="margin:0 0 4px">🧪 ${cc_e(cc_t(frm, "Soil test", "माती चाचणी"))}</h5>
			   <div class="fa-cc-sub">${cc_e(
					cc_t(
						frm,
						"Enter lab values. Status and the normal range appear in the third column. Leave blank what was not tested.",
						"प्रयोगशाळा मूल्ये भरा. स्थिती व सामान्य श्रेणी तिसऱ्या स्तंभात दिसते. न तपासलेले रिकामे ठेवा."
					)
				)}</div>`
				: "";
		$w.attr("data-cc-key", key).html(`<div class="fa-cc">${title}<table class="fa-cc-tests">
			<tr><th>${cc_e(cc_t(frm, "Parameter", "घटक"))}</th><th>${cc_e(
			cc_t(frm, "Your value", "तुमचे मूल्य")
		)}</th>
			<th>${cc_e(cc_t(frm, "Result · Normal range", "निकाल · सामान्य श्रेणी"))}</th></tr>${rows.join(
			""
		)}</table></div>`);
		$w.find("input[data-cc-test]").on("input", (ev) => {
			const el = ev.currentTarget;
			const v = el.value === "" ? 0 : flt(el.value);
			frappe.model.set_value(frm.doctype, frm.docname, el.dataset.ccTest, v);
		});
	});
	if (frm.__cc_last_tests) cc_fill_test_results(frm, frm.__cc_last_tests);
}

function cc_fill_test_results(frm, tests) {
	frm.__cc_last_tests = tests;
	frm.$wrapper.find("[data-cc-res]").each((_, el) => {
		const r = tests[el.dataset.ccRes];
		el.innerHTML = r
			? `<span class="fa-cc-chip ${cc_e(r.tone)}">${cc_e(r.label)}</span>`
			: '<span class="fa-cc-chip">—</span>';
	});
}

// ── Camera: live preview, photo, video (≤ 2 min, sized to the upload limit), gallery ──
const CC_VIDEO_MAX_S = 120;
const CC_PHOTO_TAGS = [
	"Whole plant",
	"Leaf",
	"Fruit",
	"Stem",
	"Root zone",
	"Soil",
	"Pest close-up",
	"Irrigation equipment",
	"Other",
];

async function cc_upload(frm, blob, filename) {
	const max = frappe.boot.max_file_size || 25 * 1024 * 1024;
	if (blob.size > max) {
		throw new Error(
			__("The file is {0} MB; the upload limit is {1} MB.", [
				(blob.size / 1048576).toFixed(1),
				Math.floor(max / 1048576),
			])
		);
	}
	const fd = new FormData();
	fd.append("file", blob, filename);
	fd.append("is_private", 1);
	fd.append("doctype", frm.doctype);
	fd.append("docname", frm.docname);
	fd.append("folder", "Home/Attachments");
	const res = await fetch("/api/method/upload_file", {
		method: "POST",
		headers: { "X-Frappe-CSRF-Token": frappe.csrf_token, Accept: "application/json" },
		body: fd,
	});
	const out = await res.json().catch(() => ({}));
	if (!res.ok || !out.message || !out.message.file_url) {
		let msg = __("Upload failed");
		try {
			msg = JSON.parse(JSON.parse(out._server_messages)[0]).message || msg;
		} catch (e) {
			/* keep the generic text */
		}
		throw new Error(msg);
	}
	return out.message.file_url;
}

function cc_resize(source, w, h, max) {
	const s = Math.min(1, max / Math.max(w, h));
	const c = document.createElement("canvas");
	c.width = Math.round(w * s);
	c.height = Math.round(h * s);
	c.getContext("2d").drawImage(source, 0, 0, c.width, c.height);
	return new Promise((r) => c.toBlob(r, "image/jpeg", 0.88));
}

async function cc_image_file(file) {
	const url = URL.createObjectURL(file);
	try {
		const im = await new Promise((res, rej) => {
			const i = new Image();
			i.onload = () => res(i);
			i.onerror = rej;
			i.src = url;
		});
		return await cc_resize(im, im.width, im.height, 1600);
	} finally {
		URL.revokeObjectURL(url);
	}
}

async function cc_open_camera(frm) {
	if (CC_LOCKED.includes(frm.doc.status)) return;
	await farm_advisory.ensure_saved(frm);
	const cam = {
		stream: null,
		facing: "environment",
		rec: null,
		chunks: [],
		timer: null,
		added: 0,
	};
	const cases = (frm.doc.problems || []).map((p, i) => ({
		value: String(i + 1),
		label: `${i + 1}. ${__(p.problem_type || "")}`,
	}));
	const d = new frappe.ui.Dialog({
		title: cc_t(frm, "Photos & video", "फोटो व व्हिडिओ"),
		size: "large",
		fields: [
			{ fieldtype: "HTML", fieldname: "cam" },
			{
				fieldtype: "Select",
				fieldname: "tag",
				label: cc_t(frm, "Tag", "टॅग"),
				options: CC_PHOTO_TAGS.map((t) => ({ value: t, label: __(t) })),
				default: "Leaf",
			},
			{ fieldtype: "Column Break" },
			{
				fieldtype: "Select",
				fieldname: "case_no",
				label: cc_t(frm, "Evidence for diagnosis case", "निदान प्रकरणाचा पुरावा"),
				options: [{ value: "", label: "—" }, ...cases],
				default: cases.length ? "1" : "",
			},
		],
		primary_action_label: cc_t(frm, "Done", "पूर्ण"),
		primary_action: () => d.hide(),
	});
	const $c = d.fields_dict.cam.$wrapper;
	$c.html(`<div class="cc-cam-msg fa-cc-sub" style="font-size:13px"></div>
		<video class="cc-cam-video" playsinline muted autoplay style="width:100%;max-height:52vh;background:#000;border-radius:10px"></video>
		<div style="display:flex;gap:6px;flex-wrap:wrap;margin:8px 0">
			<button class="btn btn-primary btn-sm" data-cam="shot">📸 ${cc_e(
				cc_t(frm, "Capture photo", "फोटो काढा")
			)}</button>
			<button class="btn btn-default btn-sm" data-cam="rec">⏺ ${cc_e(
				cc_t(frm, "Record video", "व्हिडिओ रेकॉर्ड")
			)}</button>
			<button class="btn btn-default btn-sm" data-cam="flip">🔄 ${cc_e(
				cc_t(frm, "Flip", "बदला")
			)}</button>
			<label class="btn btn-default btn-sm" style="margin:0">🖼️ ${cc_e(
				cc_t(frm, "Gallery / phone camera", "गॅलरी / फोन कॅमेरा")
			)}
				<input type="file" accept="image/*,video/*" multiple hidden data-cam="files"></label>
		</div><div class="cc-cam-count fa-cc-sub" style="font-size:13px"></div><div class="cc-cam-thumbs" style="display:flex;gap:6px;flex-wrap:wrap"></div>`);
	const video = $c.find("video")[0];
	const msg = (t) => $c.find(".cc-cam-msg").text(t || "");
	const recBtn = $c.find('[data-cam="rec"]');

	const stop = () => {
		if (cam.stream) cam.stream.getTracks().forEach((t) => t.stop());
		cam.stream = null;
	};
	const start = async () => {
		stop();
		if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
			msg(
				cc_t(
					frm,
					"Live camera is not available here; use Gallery / phone camera.",
					"येथे थेट कॅमेरा उपलब्ध नाही; गॅलरी / फोन कॅमेरा वापरा."
				)
			);
			return;
		}
		const v = {
			facingMode: { ideal: cam.facing },
			width: { ideal: 1280 },
			height: { ideal: 720 },
		};
		try {
			cam.stream = await navigator.mediaDevices.getUserMedia({ video: v, audio: true });
		} catch (e) {
			try {
				cam.stream = await navigator.mediaDevices.getUserMedia({ video: v, audio: false });
			} catch (e2) {
				msg(
					cc_t(frm, "Camera not available: ", "कॅमेरा उपलब्ध नाही: ") +
						(e2.message || e2.name)
				);
				return;
			}
		}
		video.srcObject = cam.stream;
		try {
			await video.play();
		} catch (e) {
			/* autoplay may need a tap */
		}
		msg("");
	};
	const added = (row, url, kind) => {
		cam.added += 1;
		$c.find(".cc-cam-count").text(`✓ ${cam.added} ${cc_t(frm, "saved", "जतन केले")}`);
		$c.find(".cc-cam-thumbs").append(
			kind === "Photo"
				? `<img src="${cc_e(
						url
				  )}" style="width:72px;height:72px;object-fit:cover;border-radius:8px">`
				: `<span class="fa-cc-chip">🎥 ${cc_e(url.split("/").pop())}</span>`
		);
	};
	cam.pending = [];
	const addRow = (blob, kind, ext) => {
		const p = uploadRow(blob, kind, ext);
		cam.pending.push(p.catch(() => {}));
		return p;
	};
	const uploadRow = async (blob, kind, ext) => {
		const v = d.get_values(true) || {};
		const stamp = frappe.datetime.now_datetime().replace(/[-: ]/g, "");
		const url = await cc_upload(
			frm,
			blob,
			`${frm.doc.name}_${(v.tag || kind).replace(/\W+/g, "-")}_${stamp}.${ext}`
		);
		const row = frm.add_child("photos", {
			media_type: kind,
			[kind === "Photo" ? "image" : "video"]: url,
			plant_part: v.tag || "",
			case_no: cint(v.case_no),
			include_in_print: kind === "Photo" ? 1 : 0,
			captured_on: frappe.datetime.now_datetime(),
		});
		frm.refresh_field("photos");
		added(row, url, kind);
	};

	$c.on("click", "[data-cam]", async (ev) => {
		const a = ev.currentTarget.dataset.cam;
		if (a === "shot") {
			if (!video.videoWidth)
				return msg(cc_t(frm, "Camera is not ready yet.", "कॅमेरा अजून तयार नाही."));
			try {
				await addRow(
					await cc_resize(video, video.videoWidth, video.videoHeight, 1600),
					"Photo",
					"jpg"
				);
			} catch (e) {
				msg(e.message);
			}
		} else if (a === "flip") {
			if (cam.rec && cam.rec.state === "recording") return;
			cam.facing = cam.facing === "environment" ? "user" : "environment";
			start();
		} else if (a === "rec") {
			if (cam.rec && cam.rec.state === "recording") return cam.rec.stop();
			if (!window.MediaRecorder || !cam.stream)
				return msg(
					cc_t(
						frm,
						"Video recording is not supported here.",
						"येथे व्हिडिओ रेकॉर्डिंग शक्य नाही."
					)
				);
			const mime =
				[
					"video/webm;codecs=vp9,opus",
					"video/webm;codecs=vp8,opus",
					"video/webm",
					"video/mp4",
				].find((t) => MediaRecorder.isTypeSupported(t)) || "";
			// bitrate so that 2 minutes stay within the upload limit (10 % margin, 64 kbit/s audio)
			const max = frappe.boot.max_file_size || 25 * 1024 * 1024;
			const bps = Math.max(250000, Math.floor((max * 8 * 0.9) / CC_VIDEO_MAX_S) - 64000);
			cam.chunks = [];
			cam.rec = new MediaRecorder(cam.stream, {
				...(mime ? { mimeType: mime } : {}),
				videoBitsPerSecond: bps,
				audioBitsPerSecond: 64000,
			});
			cam.rec.ondataavailable = (e) => {
				if (e.data && e.data.size) cam.chunks.push(e.data);
			};
			cam.stopped = new Promise((resolve) => (cam.onstopped = resolve));
			cam.rec.onstop = async () => {
				clearInterval(cam.timer);
				recBtn
					.removeClass("btn-danger")
					.addClass("btn-default")
					.text("⏺ " + cc_t(frm, "Record video", "व्हिडिओ रेकॉर्ड"));
				const type = (cam.rec.mimeType || mime || "video/webm").split(";")[0];
				try {
					await addRow(
						new Blob(cam.chunks, { type }),
						"Video",
						type.includes("mp4") ? "mp4" : "webm"
					);
				} catch (e) {
					msg(e.message);
				} finally {
					cam.onstopped();
				}
			};
			cam.rec.start(1000);
			const t0 = Date.now();
			recBtn.removeClass("btn-default").addClass("btn-danger");
			cam.timer = setInterval(() => {
				const s = Math.round((Date.now() - t0) / 1000);
				recBtn.text(`⏹ ${s}s / ${CC_VIDEO_MAX_S}s`);
				if (s >= CC_VIDEO_MAX_S && cam.rec.state === "recording") cam.rec.stop();
			}, 500);
		}
	});
	$c.on("change", 'input[data-cam="files"]', async (ev) => {
		for (const f of ev.currentTarget.files) {
			try {
				if (f.type.startsWith("video/"))
					await addRow(f, "Video", (f.name.split(".").pop() || "webm").toLowerCase());
				else await addRow(await cc_image_file(f), "Photo", "jpg");
			} catch (e) {
				msg(e.message);
			}
		}
		ev.currentTarget.value = "";
	});
	d.onhide = async () => {
		if (cam.rec && cam.rec.state === "recording") {
			cam.rec.stop();
			await cam.stopped; // the recording is added and uploaded before the save
		}
		await Promise.all(cam.pending);
		stop();
		if (cam.added) {
			await frm.save();
		}
	};
	d.show();
	start();
}

// ── Diagnosis case numbers are positions: photos follow their case when one is removed or moved ──
function cc_snapshot_cases(frm) {
	frm.__cc_cases = (frm.doc.problems || []).map((r) => r.name);
}

function cc_remap_cases(frm) {
	const before = frm.__cc_cases || [];
	const after = (frm.doc.problems || []).map((r) => r.name);
	let changed = false;
	(frm.doc.photos || []).forEach((m) => {
		const n = cint(m.case_no);
		if (!n || n > before.length) return;
		const to = after.indexOf(before[n - 1]) + 1; // 0: its case was deleted
		if (to !== n) {
			m.case_no = to;
			changed = true;
		}
	});
	cc_snapshot_cases(frm);
	if (changed) {
		frm.refresh_field("photos");
		frm.dirty();
	}
}

// ── Voice input for the symptoms of a diagnosis case (browser speech-to-text) ─────────
function cc_speak(frm) {
	const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
	if (!SR) {
		frappe.msgprint(
			cc_t(
				frm,
				"Voice input is not supported in this browser (try Chrome).",
				"या ब्राउझरमध्ये आवाज इनपुट उपलब्ध नाही (Chrome वापरा)."
			)
		);
		return;
	}
	const rows = frm.doc.problems || [];
	if (!rows.length) {
		frappe.msgprint(cc_t(frm, "Add a diagnosis case first.", "आधी निदान प्रकरण जोडा."));
		return;
	}
	frappe.prompt(
		{
			fieldname: "case_no",
			fieldtype: "Select",
			reqd: 1,
			label: cc_t(frm, "Diagnosis case", "निदान प्रकरण"),
			options: rows.map((p, i) => ({
				value: String(i + 1),
				label: `${i + 1}. ${__(p.problem_type || "")}`,
			})),
			default: "1",
		},
		(v) => {
			const row = rows[cint(v.case_no) - 1];
			const r = new SR();
			r.lang = farm_advisory.lang_key(frm.doc.report_language) === "mr" ? "mr-IN" : "en-IN";
			r.onresult = (ev) => {
				const t = ev.results[0][0].transcript;
				frappe.model.set_value(
					row.doctype,
					row.name,
					"observation",
					row.observation ? `${row.observation} ${t}` : t
				);
				frappe.show_alert({
					message: cc_t(frm, "Added to case ", "प्रकरणात जोडले ") + v.case_no,
					indicator: "green",
				});
			};
			r.onerror = (ev) =>
				frappe.show_alert({
					message: __("Voice input: {0}", [ev.error]),
					indicator: "orange",
				});
			r.start();
			frappe.show_alert({
				message: cc_t(frm, "Listening… speak now", "ऐकत आहे… बोला"),
				indicator: "blue",
			});
		},
		cc_t(frm, "Speak symptoms", "लक्षणे बोला"),
		cc_t(frm, "Start", "सुरू करा")
	);
}

// v5 "Load demo data": fills this NEW form only; nothing is saved until the user saves.
async function cc_load_demo(frm) {
	if (!frm.is_new()) return;
	const has_data =
		frm.doc.first_name || frm.doc.mobile_no || (frm.doc.crop_blocks || []).some((b) => b.crop);
	if (
		has_data &&
		!(await new Promise((ok) =>
			frappe.confirm(
				__("Replace what is on this form with the demo visit?"),
				() => ok(true),
				() => ok(false)
			)
		))
	)
		return;
	const r = await frappe.call("farm_advisory.api.get_demo_consultation");
	const { parent = {}, tables = {} } = r.message || {};
	for (const [table, rows] of Object.entries(tables)) {
		frm.clear_table(table);
		rows.forEach((row) => frm.add_child(table, row));
		frm.refresh_field(table);
	}
	await frm.set_value(parent);
	cc_recalc(frm);
	frappe.show_alert({
		message: __("Demo visit loaded. Choose the customer, then save – or discard it."),
		indicator: "blue",
	});
}

// ── Spray Schedule module: this farmer's schedules on the consultation ──────────────────
async function cc_render_spray_schedules(frm) {
	const f = frm.fields_dict.spray_schedules_html;
	if (!f) return;
	if (frm.is_new()) {
		f.$wrapper.html(
			`<div class="text-muted small">${cc_e(
				cc_t(
					frm,
					'Save the visit, then use "Schedule Spray".',
					'भेट जतन करा, नंतर "Schedule Spray" वापरा.'
				)
			)}</div>`
		);
		return;
	}
	const r = await frappe.call({
		method: "farm_advisory.api.get_consultation_spray_schedules",
		args: { consultation: frm.doc.name },
	});
	const { allowed, can_create, rows = [] } = r.message || {};
	if (!allowed) {
		f.$wrapper.html(
			`<div class="text-muted small">${cc_e(
				cc_t(
					frm,
					"You do not have access to Spray Schedules.",
					"फवारणी वेळापत्रक पाहण्याची परवानगी नाही."
				)
			)}</div>`
		);
		return;
	}
	const d = (v) => (v ? frappe.datetime.str_to_user(v) : "–");
	const head = [
		["Schedule", "वेळापत्रक"],
		["Date", "तारीख"],
		["Crop", "पीक"],
		["Area", "क्षेत्र"],
		["Sprays", "फवारण्या"],
		["Next spray", "पुढील फवारणी"],
		["Visit", "भेट"],
	]
		.map(([en, mr]) => `<th>${cc_e(cc_t(frm, en, mr))}</th>`)
		.join("");
	const body = rows
		.map((x) => {
			const mine = x.crop_consultation === frm.doc.name;
			const visit = mine
				? `<span class="indicator-pill green">${cc_e(
						cc_t(frm, "This visit", "ही भेट")
				  )}</span>`
				: cc_e(x.crop_consultation || "–");
			return `<tr${mine ? ' style="background:var(--green-50,#f0fdf4)"' : ""}>
			<td><a href="${frappe.utils.get_form_link("Spray Schedule", x.name)}" data-cc-ss="${cc_e(
				x.name
			)}"><b>${cc_e(x.name)}</b></a></td>
			<td>${d(x.posting_date)}</td><td>${cc_e(x.crop || "")}${
				x.variety ? " · " + cc_e(x.variety) : ""
			}</td>
			<td>${x.area ? cc_e(String(x.area) + " " + (x.area_unit || "")) : ""}</td><td>${
				x.sprays || 0
			}</td><td>${d(x.next_spray)}</td><td>${visit}</td></tr>`;
		})
		.join("");
	const empty = `<div class="text-muted" style="padding:8px 0">${cc_e(
		cc_t(
			frm,
			"No Spray Schedules for this farmer yet.",
			"या शेतकऱ्यासाठी अजून फवारणी वेळापत्रक नाही."
		)
	)}</div>`;
	const btn = can_create
		? `<button class="btn btn-primary btn-sm" data-cc-schedule>🧴 ${cc_e(
				cc_t(frm, "Schedule Spray", "फवारणी नियोजन")
		  )}</button>`
		: "";
	const list = `/desk/spray-schedule?customer=${encodeURIComponent(frm.doc.customer || "")}`;
	f.$wrapper.html(`<div class="fa-cc-ss">
		<div style="display:flex;gap:8px;align-items:center;margin-bottom:8px">${btn}
			<a class="btn btn-default btn-sm" href="${list}">${cc_e(
		cc_t(frm, "All schedules of this farmer", "या शेतकऱ्याची सर्व वेळापत्रके")
	)}</a></div>
		${
			rows.length
				? `<div style="overflow-x:auto"><table class="table table-bordered table-sm" style="font-size:12.5px;margin:0"><thead><tr>${head}</tr></thead><tbody>${body}</tbody></table></div>`
				: empty
		}
	</div>`);
	f.$wrapper.find("[data-cc-schedule]").on("click", () => cc_make_spray_schedule(frm));
}

// ── Crop blocks as fields, laid out like Spray Schedule / Basal Dose "Crop & Plot" ─────
// One block of real form controls per crop block. They edit the same crop_blocks rows
// through frappe.model.set_value, so the row handlers above (spacing from the crop,
// manual plant count) and the server preview run exactly as before. Plant age, area in
// acres and plants per acre are the server's figures.
const CB_DT = "Crop Consultation Block";
const CB_OPTS = (f) => (frappe.meta.get_docfield(CB_DT, f) || {}).options || "";
const CB_FIELDS = {
	crop: () => ({ fieldtype: "Link", options: "Farm Crop", en: "Crop", reqd: 1 }),
	variety: (c) => ({
		fieldtype: "Link",
		options: "Farm Crop Variety",
		en: "Variety",
		get_query: () => ({ filters: { crop: c.crop || "" } }),
	}),
	crop_stage: () => ({ fieldtype: "Select", options: CB_OPTS("crop_stage"), en: "Crop Stage" }),
	bahar: () => ({ fieldtype: "Select", options: CB_OPTS("bahar"), en: "Bahar" }),
	irrigation_method: () => ({
		fieldtype: "Select",
		options: CB_OPTS("irrigation_method"),
		en: "Irrigation Method",
	}),
	age_mode: () => ({ fieldtype: "Select", options: CB_OPTS("age_mode"), en: "Plant Age By" }),
	plantation_date: () => ({
		fieldtype: "Date",
		en: "Date of Plantation",
		description: __("For a crop not planted yet, enter the planned planting date."),
	}),
	age_value: () => ({ fieldtype: "Float", en: "Plant Age", non_negative: 1 }),
	age_unit: () => ({ fieldtype: "Select", options: CB_OPTS("age_unit"), en: "Age Unit" }),
	area: () => ({ fieldtype: "Float", en: "Area", non_negative: 1 }),
	area_unit: () => ({ fieldtype: "Select", options: CB_OPTS("area_unit"), en: "Area Unit" }),
	spacing_unit: () => ({
		fieldtype: "Select",
		options: CB_OPTS("spacing_unit"),
		en: "Spacing Unit",
	}),
	row_spacing: () => ({ fieldtype: "Float", en: "Row Spacing", non_negative: 1 }),
	plant_spacing: () => ({ fieldtype: "Float", en: "Plant Spacing", non_negative: 1 }),
	plant_count: () => ({
		fieldtype: "Int",
		en: "No. of Plants (Area ÷ Spacing)",
		non_negative: 1,
		description: __("Calculated automatically; typing a number switches to manual."),
	}),
	plants_manual: () => ({
		fieldtype: "Check",
		en: "Plant count entered manually",
		description: __("Untick to return to the automatic count."),
	}),
};
const CB_MR = {
	"Date of Plantation": "लागवडीची तारीख",
	"No. of Plants (Area ÷ Spacing)": "झाडांची संख्या (क्षेत्र ÷ अंतर)",
	"Plant count entered manually": "झाडांची संख्या स्वतः भरली",
	"Area (acre)": "क्षेत्र (एकर)",
	"Crop Details": "पीक माहिती",
	"Area, Spacing & Plants": "क्षेत्र, अंतर व झाडे",
};
const CB_LAYOUT = [
	{
		key: "crop",
		en: "Crop Details",
		cols: [
			["crop", "variety", "crop_stage"],
			["age_mode", "plantation_date", "age_value", "age_unit", "@plant_age"],
			["bahar", "irrigation_method"],
		],
	},
	{
		key: "plot",
		en: "Area, Spacing & Plants",
		note: [
			"Plants = Area ÷ (row × plant spacing), to the nearest whole plant. Plant age is counted to the visit date.",
			"झाडे = क्षेत्र ÷ (ओळ × झाड अंतर). झाडाचे वय भेटीच्या तारखेपर्यंत मोजले जाते.",
		],
		cols: [
			["area", "area_unit", "@area_acre"],
			["spacing_unit", "row_spacing", "plant_spacing"],
			["@plants_per_acre", "plant_count", "plants_manual"],
		],
	},
];
const CB_STATIC = {
	plant_age: (c) => ({ en: "Plant Age", value: c.plant_age || "—" }),
	area_acre: (c) => ({
		en: "Area (acre)",
		value: flt(c.area_acre) ? format_number(c.area_acre, null, 4) : "—",
	}),
	plants_per_acre: (c) => ({
		en: "Plants per Acre",
		value: cint(c.plants_per_acre) ? format_number(c.plants_per_acre, null, 0) : "—",
	}),
};
const CB_CSS = `
.fa-cb { display: flex; flex-direction: column; gap: 18px; }
.fa-cb-block { border: 1px solid var(--border-color); border-radius: var(--border-radius-md, 8px); }
.fa-cb-head { display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center; gap: 8px;
	padding: 10px 16px; border-bottom: 1px solid var(--border-color); background: var(--subtle-fg, var(--control-bg)); }
.fa-cb-head h4 { margin: 0; font-size: var(--text-lg, 16px); font-weight: 600; }
.fa-cb-sub { padding: 14px 16px 4px; }
.fa-cb-sub + .fa-cb-sub { border-top: 1px solid var(--border-color); }
.fa-cb-sub h5 { margin: 0 0 6px; font-size: var(--text-base, 14px); font-weight: 600; }
.fa-cb-note { color: var(--text-muted); font-size: var(--text-sm, 12px); margin-bottom: 10px; }
.fa-cb-static .control-value { min-height: 32px; }
/* these controls are not real form fields: hide Frappe's Alt-key fieldname hint (cb_1_crop …) */
.fa-cb .tooltip-content { display: none !important; }
`;

function cb_label(frm, en, key) {
	const mr = (key && CC_LABELS.crop_blocks[key]) || CB_MR[en];
	return mr ? cc_t(frm, __(en), mr) : __(en);
}
function cb_value(c, f) {
	const v = c[f];
	if (["area", "row_spacing", "plant_spacing", "age_value"].includes(f)) return flt(v);
	if (["plant_count", "plants_manual"].includes(f)) return cint(v);
	return v == null ? "" : v;
}
function cb_visible(c, f) {
	const direct = c.age_mode === "Enter directly";
	if (f === "plantation_date") return !direct;
	if (f === "age_value" || f === "age_unit") return direct;
	return true;
}
function cb_editable(frm) {
	return (
		!CC_LOCKED.includes(frm.doc.status) &&
		!!(frm.perm && frm.perm[0] && frm.perm[0].write) &&
		!frm.doc.docstatus
	);
}
function cb_signature(frm) {
	return JSON.stringify([
		cb_editable(frm),
		farm_advisory.lang_key(frm.doc.report_language),
		(frm.doc.crop_blocks || []).map((c) => [c.name, c.idx, c.age_mode || ""]),
	]);
}
function cb_title(frm, c) {
	return `${cb_label(frm, "Block", "block_no")} ${c.idx}${c.crop ? " — " + c.crop : ""}${
		c.variety ? " (" + c.variety + ")" : ""
	}`;
}

function cc_render_blocks(frm) {
	const field = frm.get_field("crop_blocks_html");
	if (!field || !field.$wrapper) return;
	frappe.dom.set_style(CB_CSS, "fa-cb-style");
	const sig = cb_signature(frm);
	if (frm.__cb_sig === sig && frm.__cb_wrapper === field.$wrapper.get(0))
		return cc_update_blocks(frm);
	frm.__cb_sig = sig;
	frm.__cb_wrapper = field.$wrapper.get(0);
	frm.__cb_controls = [];
	const edit = cb_editable(frm);
	const $root = $(`<div class="fa-cb"></div>`);
	const blocks = frm.doc.crop_blocks || [];
	if (!blocks.length)
		$root.append(`<div class="text-muted">${__("No crop blocks added yet.")}</div>`);
	blocks.forEach((c) => {
		const $b = $(`<section class="fa-cb-block" data-block="${cc_e(c.name)}">
			<header class="fa-cb-head"><h4></h4>
			${
				edit
					? `<button type="button" class="btn btn-xs btn-default" data-action="remove-block">${__(
							"Remove Block"
					  )}</button>`
					: ""
			}
			</header></section>`);
		$b.find("h4").text(cb_title(frm, c));
		CB_LAYOUT.forEach((sec) => {
			const $sub = $(`<div class="fa-cb-sub" data-sub="${sec.key}"><h5>${cc_e(
				cb_label(frm, sec.en)
			)}</h5>
				${
					sec.note
						? `<div class="fa-cb-note">${cc_e(
								cc_t(frm, __(sec.note[0]), sec.note[1])
						  )}</div>`
						: ""
				}<div class="row"></div></div>`);
			sec.cols.forEach((col) => {
				const $col = $(`<div class="col-sm-4"></div>`).appendTo($sub.find(".row"));
				col.forEach((f) => {
					if (f.startsWith("@")) {
						const key = f.slice(1),
							s = CB_STATIC[key](c);
						$col.append(`<div class="frappe-control fa-cb-static" data-static="${key}"><div class="form-group">
							<div class="clearfix"><label class="control-label">${cc_e(cb_label(frm, s.en, key))}</label></div>
							<div class="control-value like-disabled-input">${cc_e(s.value)}</div></div></div>`);
						return;
					}
					if (!cb_visible(c, f)) return;
					const spec = CB_FIELDS[f](c);
					const df = {
						...spec,
						label: cb_label(frm, spec.en, f),
						fieldname: `cb_${c.idx}_${f}`,
						read_only: edit ? 0 : 1,
					};
					delete df.en;
					const control = frappe.ui.form.make_control({
						df: {
							...df,
							onchange() {
								cb_on_change(frm, c, f, control.get_value());
							},
						},
						parent: $col,
						render_input: true,
					});
					control.set_input(cb_value(c, f));
					control.refresh();
					frm.__cb_controls.push({ control, block: c, field: f });
				});
			});
			$b.append($sub);
		});
		$root.append($b);
	});
	if (edit) {
		$root.append(`<div><button type="button" class="btn btn-sm btn-primary" data-action="add-block">
			${frappe.utils.icon("add", "xs")} ${__("Add Crop Block")}</button></div>`);
	}
	field.$wrapper.empty().append($root);
	field.$wrapper
		.off("click.cb")
		.on("click.cb", "[data-action=add-block]", () => cb_add(frm))
		.on("click.cb", "[data-action=remove-block]", (e) =>
			cb_remove(frm, $(e.currentTarget).closest("[data-block]").attr("data-block"))
		);
}

function cc_update_blocks(frm) {
	if (frm.__cb_sig !== cb_signature(frm)) return cc_render_blocks(frm);
	const active = document.activeElement;
	(frm.__cb_controls || []).forEach(({ control, block, field }) => {
		const row = (frm.doc.crop_blocks || []).find((x) => x.name === block.name) || block;
		if (control.$wrapper && control.$wrapper.get(0).contains(active)) return;
		const now = cb_value(row, field);
		if (JSON.stringify(control.get_value() ?? "") !== JSON.stringify(now ?? ""))
			control.set_input(now);
	});
	const field = frm.get_field("crop_blocks_html");
	(frm.doc.crop_blocks || []).forEach((c) => {
		const $b = field.$wrapper.find(`.fa-cb-block[data-block="${c.name}"]`);
		$b.find(".fa-cb-head h4").text(cb_title(frm, c));
		Object.keys(CB_STATIC).forEach((key) =>
			$b.find(`[data-static="${key}"] .control-value`).text(CB_STATIC[key](c).value)
		);
	});
}

function cb_on_change(frm, c, f, v) {
	const row = (frm.doc.crop_blocks || []).find((x) => x.name === c.name);
	if (!row) return;
	if (JSON.stringify(cb_value({ [f]: v }, f)) === JSON.stringify(cb_value(row, f))) return;
	// set_value runs the Crop Consultation Block handlers: crop spacing, manual count, preview
	frappe.model
		.set_value(CB_DT, row.name, f, cb_value({ [f]: v }, f))
		.then(() => cc_render_blocks(frm));
}

function cb_add(frm) {
	frm.add_child("crop_blocks", {
		area_unit: "Acre",
		spacing_unit: "Feet",
		age_mode: "From planting date",
	});
	frm.refresh_field("crop_blocks");
	frm.dirty();
	cc_render_blocks(frm);
	cc_recalc(frm);
}

function cb_remove(frm, name) {
	const row = (frm.doc.crop_blocks || []).find((x) => x.name === name);
	if (!row) return;
	frappe.confirm(
		__(
			"Remove block {0}{1}? Diagnosis cases point to blocks by number, so check them after removing.",
			[row.idx, row.crop ? " (" + cc_e(row.crop) + ")" : ""]
		),
		() => {
			frappe.model.clear_doc(CB_DT, name);
			(frm.doc.crop_blocks || []).forEach((r, i) => {
				r.idx = i + 1;
			});
			frm.refresh_field("crop_blocks");
			frm.dirty();
			cc_render_blocks(frm);
			cc_recalc(frm);
		}
	);
}
