import "../globals.css";
import type { ReactNode } from "react";

export default function UserLayout({ children }: { children: ReactNode }) {
  return (
    <div style={{ padding: 16 }}>
      {children}
    </div>
  );
}