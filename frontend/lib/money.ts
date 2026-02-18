//used everywhere that costs/ prices are totalled

export function formatPence(pence: number | null | undefined): string {
    const v = typeof pence === "number" ? pence : 0;
    const pounds = v / 100;
    return pounds.toLocaleString("en-GB", {
      style: "currency",
      currency: "GBP",
    });
  }