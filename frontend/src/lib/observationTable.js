/**
 * Observation table helpers — Total row for Amount & GST columns (Sample-5 style).
 */

export function isObservationTotalRow(row) {
  return String((row || [])[0] || "")
    .trim()
    .toLowerCase() === "total";
}

export function stripObservationTotalRows(rows) {
  return (rows || []).filter((r) => !isObservationTotalRow(r));
}

function parseNumericCell(value) {
  const raw = String(value ?? "").trim();
  if (!raw) return null;
  const cleaned = raw.replace(/,/g, "").replace(/[^\d.-]/g, "");
  if (!cleaned || cleaned === "-" || cleaned === ".") return null;
  const n = Number(cleaned);
  return Number.isFinite(n) ? n : null;
}

function formatTotalNumber(n) {
  const rounded = Math.round(n * 100) / 100;
  if (Number.isInteger(rounded)) return String(rounded);
  return rounded.toFixed(2);
}

function findSumColumnIndexes(headers) {
  const normalized = (headers || []).map((h) => String(h || "").trim().toLowerCase());
  let amountIdx = normalized.findIndex((h) => h === "amount");
  if (amountIdx < 0) {
    amountIdx = normalized.findIndex((h) => h.includes("amount") && !h.includes("gst"));
  }
  const gstIdx = normalized.findIndex(
    (h) => h.includes("gst") || h.includes("gst on other charges"),
  );
  return { amountIdx, gstIdx };
}

/**
 * Returns rows with a trailing Total row summing Amount and GST on other charges.
 * Existing Total rows are replaced.
 */
export function withObservationTableTotal(headers, rows) {
  const h = Array.isArray(headers) ? headers : [];
  const dataRows = stripObservationTotalRows(rows).map((r) => [...(r || [])]);
  if (!h.length && !dataRows.length) {
    return { headers: h, rows: dataRows };
  }

  const width = Math.max(h.length, ...dataRows.map((r) => (r || []).length), 1);
  const { amountIdx, gstIdx } = findSumColumnIndexes(h);

  if (amountIdx < 0 && gstIdx < 0) {
    return { headers: h, rows: dataRows };
  }

  let amountSum = 0;
  let gstSum = 0;
  let hasAmount = false;
  let hasGst = false;

  for (const row of dataRows) {
    if (amountIdx >= 0) {
      const n = parseNumericCell(row[amountIdx]);
      if (n != null) {
        amountSum += n;
        hasAmount = true;
      }
    }
    if (gstIdx >= 0) {
      const n = parseNumericCell(row[gstIdx]);
      if (n != null) {
        gstSum += n;
        hasGst = true;
      }
    }
  }

  if (!hasAmount && !hasGst) {
    return { headers: h, rows: dataRows };
  }

  const total = Array.from({ length: width }, () => "");
  total[0] = "Total";
  if (amountIdx >= 0 && hasAmount) total[amountIdx] = formatTotalNumber(amountSum);
  if (gstIdx >= 0 && hasGst) total[gstIdx] = formatTotalNumber(gstSum);

  return { headers: h, rows: [...dataRows, total] };
}
