frappe.query_reports["Diagnosis Case Register"] = {
	filters: [
		{
			fieldname: "from_date",
			label: __("From Visit Date"),
			fieldtype: "Date",
			default: frappe.datetime.add_months(frappe.datetime.get_today(), -3),
		},
		{
			fieldname: "to_date",
			label: __("To Visit Date"),
			fieldtype: "Date",
			default: frappe.datetime.get_today(),
		},
		{ fieldname: "customer", label: __("Customer"), fieldtype: "Link", options: "Customer" },
		{ fieldname: "village", label: __("Village"), fieldtype: "Link", options: "Farm Village" },
		{ fieldname: "branch", label: __("Branch"), fieldtype: "Link", options: "Branch" },
		{
			fieldname: "prescription_status",
			label: __("Prescription Status"),
			fieldtype: "Select",
			options: "\nDraft\nAgronomist Approved\nIssued to Farmer",
		},
		{ fieldname: "crop", label: __("Crop"), fieldtype: "Link", options: "Farm Crop" },
		{
			fieldname: "problem_type",
			label: __("Problem"),
			fieldtype: "Select",
			options:
				"\nInsect / Pest\nDisease\nNutrient deficiency\nWeed\nWater stress\nSalinity\nPhysiological disorder\nUnknown / Other",
		},
		{
			fieldname: "severity",
			label: __("Severity"),
			fieldtype: "Select",
			options: "\nLow\nMedium\nHigh\nCritical",
		},
		{
			fieldname: "without_evidence",
			label: __("Only cases without evidence"),
			fieldtype: "Check",
		},
	],
	formatter(value, row, column, data, default_formatter) {
		value = default_formatter(value, row, column, data);
		const c = {
			Normal: "--green-600",
			Watch: "--yellow-700",
			Action: "--red-600",
			Planned: "--blue-600",
			Done: "--green-600",
			Skipped: "--gray-600",
			High: "--red-600",
			Critical: "--red-600",
		}[data && data[column.fieldname]];
		if (c && ["tone", "status", "severity"].includes(column.fieldname)) {
			value = `<span style="color:var(${c});font-weight:600">${value}</span>`;
		}
		return value;
	},
};
