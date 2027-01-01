import { SalesDocManager } from "@/components/SalesDocManager";

export default function QuotationsPage() {
  return (
    <SalesDocManager
      endpoint="quotations"
      title="Quotations"
      subtitle="Price offers, approvals, revisions, and conversion to proforma invoices"
      convertLabel="Convert → PI"
    />
  );
}
