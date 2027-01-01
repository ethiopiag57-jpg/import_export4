import { SalesDocManager } from "@/components/SalesDocManager";

export default function SalesOrdersPage() {
  return (
    <SalesDocManager
      endpoint="sales-orders"
      title="Sales Orders"
      subtitle="Confirmed export orders tracking ordered, shipped, and remaining quantities"
      canRevise={false}
    />
  );
}
