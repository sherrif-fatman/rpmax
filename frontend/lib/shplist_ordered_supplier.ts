// frontend/lib/shplist_ordered_supplier.ts

export type SupplierGroup<T> = {
  supplier: string;
  items: T[];
  totals: {
    reimbursement_pence: number;
    purchase_pence: number;
    residual_pence: number;
    margin_pct: number | null; // residual / reimbursement
    packs: number;
  };
};

type ListItemLike = {
  supplier: string | null;
  qty: number;
  reimbursementPerPackPence: number;
  purchasePerPackPence: number;
  residualPerPackPence: number;
};

export function groupShoppingListBySupplier<T extends ListItemLike>(
  items: T[],
  opts?: { unknownLabel?: string }
): SupplierGroup<T>[] {
  const unknown = opts?.unknownLabel ?? "Unknown supplier";
  const map = new Map<string, SupplierGroup<T>>();

  for (const it of items) {
    const supplier = (it.supplier || "").trim() || unknown;

    const reimb = (it.qty || 0) * (it.reimbursementPerPackPence || 0);
    const purch = (it.qty || 0) * (it.purchasePerPackPence || 0);

    const residualPerPackPence =
      (it.reimbursementPerPackPence || 0) - (it.purchasePerPackPence || 0);

    const resid = (it.qty || 0) * residualPerPackPence;

    if (!map.has(supplier)) {
      map.set(supplier, {
        supplier,
        items: [],
        totals: {
          reimbursement_pence: 0,
          purchase_pence: 0,
          residual_pence: 0,
          margin_pct: null,
          packs: 0,
        },
      });
    }

    const g = map.get(supplier)!;
    g.items.push(it);
    g.totals.reimbursement_pence += reimb;
    g.totals.purchase_pence += purch;
    g.totals.residual_pence += resid;
    g.totals.packs += it.qty || 0;
  }

  const groups = Array.from(map.values());

  for (const g of groups) {
    g.totals.margin_pct =
      g.totals.reimbursement_pence > 0
        ? (g.totals.residual_pence / g.totals.reimbursement_pence) * 100
        : null;

    // within supplier: best lines first
    g.items.sort((a, b) => {
      const aResidual =
        (a.reimbursementPerPackPence || 0) - (a.purchasePerPackPence || 0);
      const bResidual =
        (b.reimbursementPerPackPence || 0) - (b.purchasePerPackPence || 0);

      return (b.qty * bResidual) - (a.qty * aResidual);
    });
  }

  // suppliers: best suppliers first
  groups.sort((a, b) => b.totals.residual_pence - a.totals.residual_pence);

  return groups;
}
  
