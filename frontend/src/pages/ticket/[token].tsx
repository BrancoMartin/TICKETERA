import { useRouter } from "next/router";
import Layout from "@/components/Layout";
import TicketView from "@/components/TicketView";
import { Loading } from "@/components/States";

export default function TicketByTokenPage() {
  const router = useRouter();
  const { token } = router.query;

  if (typeof token === "string" && token) return <TicketView token={token} />;

  return (
    <Layout title="Mi entrada">
      <div className="container section section--narrow">
        <Loading label="Cargando tu entrada..." />
      </div>
    </Layout>
  );
}
