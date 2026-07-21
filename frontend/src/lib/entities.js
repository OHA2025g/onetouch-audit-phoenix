/** Entity code → display name (mirrors backend ENTITIES_META). */
export const ENTITY_NAMES = {
  PP: "Phoenix Palladium",
  PMM: "PMC Mumbai",
  PMP: "PMC Pune",
  PMB: "PMC Bangalore",
  PMC: "PMC Chennai",
  PCH: "Palladium Chennai",
  PPA: "Phoenix Palassio",
  PUL: "PUL",
  PUB: "PUB",
  PAH: "Palladium Ahmedabad",
  PCI: "Phoenix Citadel",
  MOA: "Mall of Asia",
  MOM: "Mall of Millennium",
};

/** Resolve full entity name from a row object or entity code. */
export function entityName(rowOrCode) {
  if (rowOrCode == null) return "-";
  if (typeof rowOrCode === "object") {
    return rowOrCode.entity_name || ENTITY_NAMES[rowOrCode.entity] || rowOrCode.entity || "-";
  }
  return ENTITY_NAMES[rowOrCode] || rowOrCode || "-";
}

/** Filter dropdown options: value = code, label = full name. */
export function entityFilterOptions(codes) {
  return [...new Set(codes)].filter(Boolean).sort().map((code) => ({
    value: code,
    label: entityName(code),
  }));
}
