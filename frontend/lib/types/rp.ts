export type DtListingMeta = {
    dtPart: string;          // e.g. "Part VIII"
    listingName: string;     // the selected listing title
    dtPrice: number;         // Drug Tariff price
    payCategory: string;     // e.g. "A", "C", etc.
    vppid: string;           // the VMPP/VPP id used by your endpoint
  };
  
  export type Top5Item = {
    productName: string;
    supplier: string;
    purchasePrice: number;
    residual: number;        // dtPrice - purchasePrice (or backend calc)
    gtin?: string | null;
  };
  
  export type Top5Response = {
    listing: {
      vppid: string;
      name: string | null;
      dt: string | null;
      pay_catcd: string | null;
  
      dt_price: string | null;        // base display (GBP)
      dt_price_pence: number | null;  // base pence
  
      // ✅ concession overlay
      dt_base_price_pence: number | null;
      dt_effective_price_pence: number | null;
      dt_effective_price: string | null; // effective display (GBP)
      is_concession: boolean;
      dt_uplift_pence: number;
    };
  
    top5: Array<{
      appid: string;
      gtin: string | null;
      product_name: string;
      supplier: string;
  
      purchase_price: string | null;
      purchase_price_pence: number | null;
  
      residual_profit_per_pack: string | null;
      residual_profit_per_pack_pence: number | null;
    }>;
  };

  export type ListItem = {
    key: string;            // `${vppid}-${appid}` is safest
    vppid: string;
    listingName: string | null;
  
    appid: string;
    gtin: string | null;
    supplier: string;
    productName: string;
  
    qty: number;
  
    reimbursementPerPack: number; // pounds as number (e.g. 12.34)
    purchasePerPack: number;      // pounds as number
    residualPerPack: number;      // pounds as number
  };

  export type DtSeriesPoint = {
    month: string; // "YYYY-MM-DD"
    dt_price_pence: number | null;
    concession_price_pence: number | null;
    effective_price_pence: number | null;
    uplift_pence: number | null;
    is_concession: boolean;
  };
  
  export type DtSeriesStats = {
    window_months: number;
    months_with_data: number;
  
    avg_dt_price_pence: number | null;
    avg_effective_price_pence: number | null;
  
    concession_months: number;
    pct_months_concession: number;
  
    peak_uplift_pence: number;
    last_concession_month: string | null;
  
    volatility_score: number;
  };
  
  export type DtSeriesResponse = {
    vppid: string;
    months: number;
    month_end: string; // "YYYY-MM-DD"
    points: DtSeriesPoint[];
    stats: DtSeriesStats;
  };
    
  export type DtHistoryPoint = { month: string; price_pence: number };
  export type DtHistoryResponse = { vppid: string; months: number; points: DtHistoryPoint[] };

  export type Top30Item = {
    vppid: string;
    listing_name: string | null;
  
    appid: string;
    product_name: string | null;
    supplier: string | null;
    gtin: string | null;
  
    dt_price: string | null;
    dt_price_pence: number | null;
  
    purchase_price: string | null;
    purchase_price_pence: number | null;
  
    residual_profit_per_pack: string | null;
    residual_profit_per_pack_pence: number | null;
  };
  
  export type Top30Response = {
    limit: number;
    items: Top30Item[];
  };

  export type ConcessionItem = {
    vppid: string;
    name?: string | null;
  
    dt_base_price_pence: number | null;
    dt_base_price: string | null;
  
    dt_concession_price_pence: number;
    dt_concession_price: string;
  
    dt_uplift_pence: number;
  };
  
  export type ConcessionsResponse = {
    month: string; // "2026-02-01"
    count: number;
  
    limit: number;
    offset: number;
    next_offset: number | null;
    prev_offset: number | null;
  
    items: ConcessionItem[];
  };
  