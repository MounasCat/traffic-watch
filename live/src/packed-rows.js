// Read one space-separated stream. Each integer has one or more base-32 digits.
// Bit 5 marks a continuation. Offset the character codes to keep them printable.
export function unpackRows(names, stream, width) {
  const rows = Object.create(null);
  let offset = 0;
  for (const name of names) {
    const end = stream.indexOf(" ", offset);
    // An empty row denotes an absent domain, not a vector of zeroes.
    if (offset < end) {
      const row = Array(width);
      let field = 0,
        value = 0;
      while (offset < end) {
        const digit = stream.charCodeAt(offset++) - 48;
        value = value * 32 + (digit & 31);
        if (digit < 32) {
          row[field++] = value === 0 ? null : value - 1;
          value = 0;
        }
      }
      rows[name] = row;
    }
    offset++;
  }
  return rows;
}
