export function csvText(rows) {
  const escape = (value) => {
    const text = String(value ?? "");
    const safe =
      typeof value === "string" && /^[\s\uFEFF]*[=+@-]/.test(text)
        ? "'" + text
        : text;
    return '"' + safe.replaceAll('"', '""') + '"';
  };
  return "\ufeff" + rows.map((row) => row.map(escape).join(",")).join("\r\n");
}
export function download(rows, name) {
  const link = document.createElement("a");
  link.download = name + ".csv";
  link.href = URL.createObjectURL(
    new Blob([csvText(rows)], { type: "text/csv;charset=utf-8" }),
  );
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 1000);
}
