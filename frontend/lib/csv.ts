//for download fo contents of shopping basket

function escapeCsvCell(v: unknown): string {
    const s = String(v ?? "");
    // Quote if it contains comma, quote, or newline
    if (/[",\n]/.test(s)) return `"${s.replace(/"/g, '""')}"`;
    return s;
  }
  
  export function downloadCsv(filename: string, rows: Array<Array<unknown>>) {
    const csv = rows.map((r) => r.map(escapeCsvCell).join(",")).join("\n");
    const blob = new Blob([csv], { type: "text/csv;charset=utf-8;" });
    const url = URL.createObjectURL(blob);
  
    const a = document.createElement("a");
    a.href = url;
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    a.remove();
  
    URL.revokeObjectURL(url);
  }

//for download of insights data
  export function downloadCsvFromObjects(filename: string, rows: Record<string, any>[]) {
    if (!rows.length) return;
  
    const headers = Object.keys(rows[0]);
    const escape = (v: any) => {
      const s = v === null || v === undefined ? "" : String(v);
      const needsQuotes = /[",\n]/.test(s);
      const escaped = s.replace(/"/g, '""');
      return needsQuotes ? `"${escaped}"` : escaped;
    };
  
    const csv =
      [headers.join(","), ...rows.map(r => headers.map(h => escape(r[h])).join(","))].join("\n");
  
    const blob = new Blob([csv], { type: "text/csv;charset=utf-8;" });
    const url = URL.createObjectURL(blob);
  
    const a = document.createElement("a");
    a.href = url;
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    a.remove();
  
    URL.revokeObjectURL(url);
  }
  