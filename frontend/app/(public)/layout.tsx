import type { ReactNode } from "react";

export default function PublicLayout({ children }: { children: ReactNode }) {
  return (
    <div>
      <header style={{ padding: 16, borderBottom: "1px solid #e5e7eb" }}>
        <strong>RP Max</strong>
      </header>
      <div style={{ padding: 16 }}>{children}</div>
      <footer style={{ padding: 16, borderTop: "1px solid #e5e7eb" }}>
        <small>© RP Max</small>
      </footer>
    </div>
  );
}