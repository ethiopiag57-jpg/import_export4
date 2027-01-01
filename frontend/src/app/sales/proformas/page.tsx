import { SalesDocManager } from "@/components/SalesDocManager";

export default function ProformasPage() {
  return (
    <SalesDocManager
      endpoint="proformas"
      title="Proforma Invoices"
      subtitle="Shipping terms, payment terms, revisions, and conversion to sales orders"
      convertLabel="Convert → SO"
    />
  );
}
