import type { GetServerSideProps } from "next";

/** The purchase form lives on the event page; keep old links working. */
export const getServerSideProps: GetServerSideProps = async ({ params }) => ({
  redirect: { destination: `/eventos/${encodeURIComponent(String(params?.slug ?? ""))}#comprar`, permanent: false },
});

export default function CheckoutRedirect() {
  return null;
}
