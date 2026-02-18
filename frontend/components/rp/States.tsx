export function LoadingState() {
    return (
      <div className="rounded-2xl border p-4 shadow-sm">
        <p className="text-sm text-gray-600">Loading top 5 residual profit…</p>
      </div>
    );
  }
  
  export function EmptyState() {
    return (
      <div className="rounded-2xl border p-4 shadow-sm">
        <p className="text-sm text-gray-600">
          No results returned for this listing.
        </p>
      </div>
    );
  }
  
  export function ErrorState({ message }: { message: string }) {
    return (
      <div className="rounded-2xl border border-red-200 bg-red-50 p-4 shadow-sm">
        <p className="text-sm text-red-800">Error: {message}</p>
      </div>
    );
  }
  