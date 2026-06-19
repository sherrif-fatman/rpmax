export type EpdProductSearchResult = {
    bnf_presentation_code: string;
    bnf_code_prefix: string;
    bnf_presentation_name: string;
    snomed_code: string;
    usage_count: number;
  };
  
  type EpdProductSearchResponse = {
    query: string;
    limit: number;
    count: number;
    results: EpdProductSearchResult[];
  };
  
  /**
   * Search EPD products using a name string and return the top match.
   *
   * This is used to softly link the selected RP listing to the EPD
   * analytics rail without requiring a formal DM+D ↔ EPD mapping yet.
   */
  export async function searchEpdProductTopMatch(
    query: string
  ): Promise<EpdProductSearchResult | null> {
    const trimmed = query.trim();
  
    if (!trimmed) return null;
  
    const url = `/api/epd/product-search?q=${encodeURIComponent(trimmed)}&limit=1`;
  
    const res = await fetch(url, {
      method: "GET",
      cache: "no-store",
    });
  
    if (!res.ok) {
      throw new Error(`EPD product search failed (${res.status})`);
    }
  
    const data = (await res.json()) as EpdProductSearchResponse;
  
    if (!Array.isArray(data.results) || data.results.length === 0) {
      return null;
    }
  
    return data.results[0];
  }