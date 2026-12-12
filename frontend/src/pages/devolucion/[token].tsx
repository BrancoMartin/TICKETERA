import Head from "next/head";
import { useRouter } from "next/router";
import Layout from "@/components/Layout";
import RefundRequestView from "@/components/RefundRequestView";
import { Loading } from "@/components/States";

/**
 * Refund confirmation link (`/devolucion/{token}`). The token works like a password for
 * this purchase: the page is never indexed and never sends it as a referrer.
 */
export default function RefundRequestPage() {
  const router = useRouter();
  const { token } = router.query;

  return (
    <>
      <Head>
        <meta name="robots" content="noindex" />
        <meta name="referrer" content="no-referrer" />
      </Head>
      {typeof token === "string" && token ? (
        <RefundRequestView token={token} />
      ) : (
        <Layout title="Devolución de tu compra">
          <div className="container section section--narrow">
            <Loading label="Cargando tu compra..." />
          </div>
        </Layout>
      )}
    </>
  );
}
